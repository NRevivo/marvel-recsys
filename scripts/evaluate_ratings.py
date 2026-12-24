"""Do a visitor's own star ratings make the hybrid's list better or more personal?

    uv run python scripts/evaluate_ratings.py

The rules are in configs/experiments/explicit_ratings.yaml, written before the first run:
1. fit        one ALS fit per window, without the simulated visitors. Everything after it is
              linear algebra on frozen numbers.
2. selection  choose beta and weight on the first window.
3. check      the next window; also refits the calibration curves for a sensitivity check.
4. confirm    two later years. Every arm is judged by the criteria.
5. validate   only if an arm passed.
Finished steps are saved in data/reports/explicit_ratings/ and not repeated. The served model is
not changed, and ratings of the test period are dropped as soon as the data is loaded.
"""

import argparse
import hashlib
import json
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path

import numpy as np
import pandas as pd

from recsys.compute import ExperimentLock, run_jobs, write_atomically
from recsys.evaluation import beyond_accuracy as lists_metrics
from recsys.evaluation import explicit_ratings as er
from recsys.evaluation.protocol import make_evaluation_data
from recsys.export import build_artifact
from recsys.models.calibration import fit_platt
from recsys.pipeline import (
    LOCK_PATH,
    REPO_ROOT,
    film_vectors_by_movie_id,
    load_config,
    load_ratings_and_catalog,
    make_hybrid_components,
    release_dates_by_movie_id,
    title_vectors,
)
from recsys.serving.artifact import load_artifact, save_artifact
from recsys.serving.scorer import HybridScorer

CONFIG_NAME = "experiments/explicit_ratings"
WORK = REPO_ROOT / "data" / "reports" / "explicit_ratings"
RESULTS = REPO_ROOT / "reports" / "reference" / "explicit_ratings.json"
BASELINE, CONTROL = "favorites", "shuffled"
COMPARED = ("ratings", "posneg", "combined")
ARMS = ("bias", BASELINE, "liked_real", *COMPARED, CONTROL)


# ------------------------------------------------------------------------------------- data
def fit_window(start: str, end: str, config_name: str = CONFIG_NAME, work: Path = WORK) -> str:
    """Train without the window's visitors; save the frozen model and the visitors' ratings."""
    config, rules = load_config(config_name), load_config("data")
    test_start = load_config("evaluation")["test_start"]
    if pd.Timestamp(end) > pd.Timestamp(test_start):
        raise ValueError("A window must end before the test set starts")
    ratings, catalog = load_ratings_and_catalog()
    ratings = ratings[ratings["timestamp"] < pd.Timestamp(end, tz="UTC").timestamp()]
    data = make_evaluation_data(
        ratings, start, end, rules["min_user_ratings"], rules["min_movie_ratings"],
        release_dates=release_dates_by_movie_id(catalog), availability="window_start",
    )  # fmt: skip
    past, later = data.history, data.target
    films = set(past["movie_id"])
    later = later[later["movie_id"].isin(films) & later["user_id"].isin(set(past["user_id"]))]
    visitors = sorted(set(later.loc[later["rating"] >= config["like"], "user_id"]))
    own = past["user_id"].isin(visitors)
    train = past[~own].reset_index(drop=True)
    if set(train["movie_id"]) != films:
        raise RuntimeError("A film lost all its ratings with the visitors")

    components = make_hybrid_components(film_vectors_by_movie_id(catalog), config["like"])
    components.fit(train)
    if not components.mf.converged:
        raise RuntimeError("ALS did not converge")
    folder = work / start
    artifact = build_artifact(components, train, catalog, title_vectors(catalog), start)
    save_artifact(artifact, folder / "model")
    columns = components.mf.movie_ids

    def table(rows: pd.DataFrame) -> np.ndarray:
        wide = rows.pivot(index="user_id", columns="movie_id", values="rating")
        return wide.reindex(index=visitors, columns=columns).to_numpy(dtype=float)

    arrays = {
        "user_ids": np.array(visitors), "past": table(past[own]),
        "later": table(later[later["user_id"].isin(visitors)]),
        "means": np.array([
            train.loc[train["rating"] >= config["like"], "rating"].mean(),
            train.loc[train["rating"] <= config["dislike"], "rating"].mean(),
        ]),
    }  # fmt: skip
    write_atomically(folder / "visitors.npz", lambda path: _save_arrays(path, arrays))
    return f"{len(visitors)} visitors, {len(train):,} training ratings of other users"


def _save_arrays(path, arrays: dict) -> None:
    with path.open("wb") as file:
        np.savez_compressed(file, **arrays)


@dataclass(frozen=True)
class World:
    scorer: HybridScorer
    visitors: er.Visitors
    levels: er.Levels
    titles: list[str]

    @property
    def num_films(self) -> int:
        return self.scorer.artifact.num_rated


def load_world(start: str, config: dict, work: Path = WORK) -> World:
    folder = work / start
    saved = np.load(folder / "visitors.npz")
    scorer = HybridScorer(load_artifact(folder / "model"))
    visitors = er.Visitors(saved["user_ids"], saved["past"], saved["later"])
    levels = er.Levels(config["like"], config["dislike"], config["favorite"], *saved["means"])
    titles = [t["title"] for t in scorer.artifact.manifest["titles"][: scorer.artifact.num_rated]]
    return World(scorer, visitors, levels, titles)


# --------------------------------------------------------------------------------- one window
def evidence_of(arm: str, stars, shuffled, levels: er.Levels, chosen: dict) -> er.Evidence:
    """`arm` may carry a setting: "posneg:0.25", "combined:2", "combined_fav5", ..."""
    name, _, value = arm.partition(":")
    if name == "favorites":
        return er.favorites(stars, levels)
    if name == "favorites_from_fav":
        return er.favorites(stars, levels, levels.favorite)
    if name == "liked_real":
        return er.liked_real(stars, levels)
    if name == "ratings":
        return er.ratings(stars, levels)
    if name == "shuffled":
        return er.ratings(shuffled, levels)
    if name == "posneg":
        return er.posneg(stars, levels, float(value or chosen["beta"]))
    if name in ("combined", "combined_fav5"):
        top = 5.0 if name == "combined_fav5" else None
        return er.combined(stars, levels, float(value or chosen["weight"]), top)
    raise ValueError(arm)


def run_window(
    world: World, arms: list[str], config: dict, chosen: dict, curves: dict | None = None
) -> dict:
    """(arm, length) -> per-visitor numbers (mean of the draws) and the lists of every draw.

    A visitor with fewer than h ratings is NaN at length h.
    """
    visitors, k, lengths = world.visitors, config["k"], config["lengths"]
    out: dict = {(arm, h): [] for arm in arms for h in lengths}
    for draw in range(config["draws"]):
        rng = np.random.default_rng([config["seed"], draw])
        shown_at = er.reveal(visitors.past, lengths, rng)
        for h in lengths:
            shown = shown_at[h]
            stars = np.where(shown, visitors.past, np.nan)
            shuffled = er.shuffle_stars(stars, shown, rng)
            bias = np.tile(world.scorer.artifact.baseline_bias, (len(shown), 1))
            bias_top = er.top_k(bias, shown, k)
            for arm in arms:
                spread = np.zeros(len(shown))
                if arm == "bias":
                    scores = bias
                else:
                    name, _, own_curves = arm.partition(" @")
                    evidence = evidence_of(name, stars, shuffled, world.levels, chosen)
                    used = (curves or {})[name] if own_curves else None
                    scores = er.hybrid_scores(world.scorer, evidence, used)
                    spread = er.fold_in(world.scorer, evidence).std(axis=1)
                top = er.top_k(scores, shown, k)
                row = er.judge(visitors, scores, shown, config["like"], k)
                row |= er.known_opinions(visitors, top, config["dislike"])
                row |= {"shared": er.shared_titles(top, bias_top), "taste": spread, "lists": top}
                if arm != "bias":
                    row["all_liked"] = (np.nanmin(np.where(shown, stars, 9), axis=1)
                                        >= config["like"]).astype(float)  # fmt: skip
                out[arm, h].append(row)
    result = {}
    for (arm, h), draws in out.items():
        enough = visitors.num_past >= h
        merged = {"lists": np.stack([d.pop("lists") for d in draws]), "draws": draws}
        for name in draws[0]:
            merged[name] = np.where(enough, np.mean([d[name] for d in draws], axis=0), np.nan)
        result[arm, h] = merged
    return result


# ------------------------------------------------------------------------------------ summary
class Pooled:
    """The runs of one or two windows for one cohort: numbers, differences and intervals."""

    def __init__(self, worlds: list[World], runs: list[dict], min_ratings: int, config: dict):
        self.worlds, self.runs, self.config = worlds, runs, config
        self.members = [w.visitors.num_past >= min_ratings for w in worlds]
        users = [w.visitors.user_ids[m] for w, m in zip(worlds, self.members, strict=True)]
        self.groups = np.concatenate(users)
        self.sizes = [len(u) for u in users]
        self.bootstrap = er.PairedBootstrap(self.groups, **config["bootstrap"])
        self._distances: dict = {}

    def per_user(self, arm: str, lengths: list[int], name: str) -> np.ndarray:
        """Mean over the lengths, one value per visitor and window."""
        return np.concatenate([
            np.mean([run[arm, h][name][member] for h in lengths], axis=0)
            for run, member in zip(self.runs, self.members, strict=True)
        ])  # fmt: skip

    def distances(self, arm: str, lengths: list[int]) -> list[np.ndarray]:
        """One visitors x visitors table per window: mean over draws and lengths."""
        key = arm, tuple(lengths)
        if key not in self._distances:
            self._distances[key] = [
                np.mean([
                    lists_metrics.jaccard_distances(one[member], world.num_films)
                    for h in lengths for one in run[arm, h]["lists"]
                ], axis=0)
                for world, run, member in zip(self.worlds, self.runs, self.members, strict=True)
            ]  # fmt: skip
        return self._distances[key]

    def personalization(self, arm: str, lengths: list[int]) -> float:
        return float(
            np.mean([lists_metrics.mean_pairwise(d) for d in self.distances(arm, lengths)])
        )

    def personalization_samples(self, arm: str, other: str, lengths: list[int]) -> np.ndarray:
        total = np.zeros(len(self.bootstrap))
        weights = np.array([self.bootstrap.row_weights(i) for i in range(len(self.bootstrap))])
        edges = np.cumsum([0, *self.sizes])
        pairs = zip(self.distances(arm, lengths), self.distances(other, lengths), strict=True)
        for number, (a, b) in enumerate(pairs):
            w = weights[:, edges[number] : edges[number + 1]]
            count = w.sum(axis=1) ** 2 - (w**2).sum(axis=1)
            total += ((w @ (a - b)) * w).sum(axis=1) / count
        return total / len(self.worlds)

    def table(self, arm: str, h: int) -> dict:
        ndcg = self.per_user(arm, [h], "ndcg")
        known, disliked = (self.per_user(arm, [h], n) for n in ("known", "disliked"))
        parts = []
        first: dict[str, float] = {}
        for world, run, member in zip(self.worlds, self.runs, self.members, strict=True):
            a, films = world.scorer.artifact, world.num_films
            popularity = a.item_counts / a.manifest["training"]["num_users"]
            for one in run[arm, h]["lists"]:
                lists = one[member]
                parts.append({
                    "coverage": lists_metrics.coverage(lists, films),
                    "diversity": lists_metrics.intra_list_diversity(lists, a.content).mean(),
                    "novelty_bits": lists_metrics.novelty(lists, popularity).mean(),
                    "gini": lists_metrics.gini(lists_metrics.exposure(lists, films)),
                })  # fmt: skip
                share = np.bincount(lists[:, 0], minlength=films) / len(lists)
                for title, value in zip(world.titles, share, strict=True):
                    first[title] = first.get(title, 0) + value
        total = sum(len(run[arm, h]["lists"]) for run in self.runs)
        top = max(first, key=first.get)
        return {
            "ndcg_at_5": float(ndcg.mean()),
            "ndcg_95": er.interval(self.bootstrap.mean(ndcg)),
            "recall_at_5": float(self.per_user(arm, [h], "recall").mean()),
            "personalization": self.personalization(arm, [h]),
            **{name: float(np.mean([p[name] for p in parts])) for name in parts[0]},
            "disliked_share": float(disliked.sum() / known.sum()),
            "known_titles_per_list": float(known.mean()),
            "shared_with_bias": float(self.per_user(arm, [h], "shared").mean()),
            "taste_std_stars": float(self.per_user(arm, [h], "taste").mean()),
            "top_1": {"title": top, "share": first[top] / total},
        }

    def compare(self, arm: str, other: str, lengths: list[int]) -> dict:
        """arm − other, the same visitors, 95% intervals over resampled users."""
        out = {}
        for name in ("ndcg", "recall", "shared"):
            gap = self.per_user(arm, lengths, name) - self.per_user(other, lengths, name)
            samples = self.bootstrap.mean(gap)
            out[name] = {"difference": float(gap.mean()), "interval": er.interval(samples)}
            if name == "ndcg":
                out[name]["p"] = er.p_value(samples)
        shares = []
        for one in (arm, other):
            top, bottom = (self.per_user(one, lengths, n) for n in ("disliked", "known"))
            shares.append((top.sum() / bottom.sum(), self.bootstrap.ratio(top, bottom)))
        out["disliked"] = {
            "difference": float(shares[0][0] - shares[1][0]),
            "interval": er.interval(shares[0][1] - shares[1][1]),
        }
        out["personalization"] = {
            "difference": self.personalization(arm, lengths) - self.personalization(other, lengths),
            "interval": er.interval(self.personalization_samples(arm, other, lengths)),
        }
        return out

    def by_history(self, arm: str, h: int) -> dict:
        """NDCG@5 against favorites when all h stars are high, and when one is lower."""
        gaps, all_liked = [], []
        for run, member in zip(self.runs, self.members, strict=True):
            for mine, base in zip(run[arm, h]["draws"], run[BASELINE, h]["draws"], strict=True):
                gaps.append((mine["ndcg"] - base["ndcg"])[member])
                all_liked.append(mine["all_liked"][member] > 0)
        gap, high = np.concatenate(gaps), np.concatenate(all_liked)
        return {
            "only_liked": {"share": float(high.mean()), "difference": float(gap[high].mean())},
            "some_lower": {"share": float((~high).mean()), "difference": float(gap[~high].mean())},
        }


def report(worlds, runs, arms, config, min_ratings: int, lengths: list[int]) -> tuple[Pooled, dict]:
    pooled = Pooled(worlds, runs, min_ratings, config)
    return pooled, {
        "visitors": pooled.sizes,
        "arms": {arm: {str(h): pooled.table(arm, h) for h in lengths} for arm in arms},
    }


# ------------------------------------------------------------------------------------- stages
def stage_worlds(stage: str, config: dict) -> list[World]:
    return [load_world(start, config) for start, _ in config["windows"][stage]]


def select() -> str:
    config = load_config(CONFIG_NAME)
    worlds, primary = stage_worlds("selection", config), config["primary_lengths"]
    grids = {
        "beta": [f"posneg:{v}" for v in config["grid"]["beta"]],
        "weight": [f"combined:{v}" for v in config["grid"]["weight"]],
    }
    arms = ["bias", BASELINE, "liked_real", "ratings", *grids["beta"], *grids["weight"], CONTROL]
    runs = [run_window(w, arms, config, {}) for w in worlds]
    pooled, out = report(worlds, runs, arms, config, config["cohort_min_ratings"],
                         config["lengths"])  # fmt: skip
    chosen, steps = {}, {}
    for name, options in grids.items():
        values = {arm: pooled.per_user(arm, primary, "ndcg") for arm in options}
        best = max(options, key=lambda arm: values[arm].mean())
        for arm in options:  # from small to large
            gap = values[best] - values[arm]
            error = gap.std(ddof=1) / np.sqrt(len(gap))
            steps[arm] = {"ndcg": float(values[arm].mean()), "below_best": float(gap.mean()),
                          "standard_error": float(error)}  # fmt: skip
            if name not in chosen and gap.mean() <= error:
                chosen[name] = float(arm.partition(":")[2])
    _save("selection", out | {"choice": steps, "chosen": chosen})
    return f"chosen: {chosen}"


def check() -> str:
    """The second window as it is, and new curves for the sensitivity check."""
    config, chosen = load_config(CONFIG_NAME), _load("selection")["chosen"]
    worlds = stage_worlds("check", config)
    runs = [run_window(w, list(ARMS), config, chosen) for w in worlds]
    pooled, out = report(worlds, runs, ARMS, config, config["cohort_min_ratings"],
                         config["lengths"])  # fmt: skip
    primary = config["primary_lengths"]
    out["against_favorites"] = {a: pooled.compare(a, BASELINE, primary) for a in COMPARED}
    out["curves"] = {arm: refit_curves(worlds[0], arm, config, chosen)
                     for arm in (BASELINE, *COMPARED)}  # fmt: skip
    _save("check", out)
    return f"curves refitted for {len(out['curves'])} arms"


def refit_curves(world: World, arm: str, config: dict, chosen: dict) -> dict:
    visitors, examples = world.visitors, {"mf": [], "content": []}
    member = visitors.num_past >= config["cohort_min_ratings"]
    shown_at = er.reveal(
        visitors.past, config["primary_lengths"], np.random.default_rng([config["seed"], 99])
    )
    for shown in shown_at.values():
        stars = np.where(shown, visitors.past, np.nan)
        evidence = evidence_of(arm, stars, stars, world.levels, chosen)
        z_mf, z_content = er.standardized_parts(world.scorer, evidence)
        candidate = np.isnan(visitors.past)
        liked = np.nan_to_num(visitors.later, nan=-1) >= config["like"]
        for name, z, weight in (("mf", z_mf, evidence.mf_weight),
                                ("content", z_content, evidence.content_weight)):  # fmt: skip
            rows = (member & (weight != 0).any(axis=1))[:, None] & candidate
            examples[name].append((z[rows], liked[rows]))
    curves = {}
    for name, parts in examples.items():
        curve = fit_platt(*(np.concatenate(column) for column in zip(*parts, strict=True)))
        curves[name] = [curve.slope, curve.intercept]
    return curves


def confirm(stage: str = "confirmation") -> str:
    config, chosen = load_config(CONFIG_NAME), _load("selection")["chosen"]
    curves = _load("check")["curves"]
    worlds, primary = stage_worlds(stage, config), config["primary_lengths"]
    refitted = [f"{arm} @refitted" for arm in curves]
    checks = ["favorites_from_fav", "combined_fav5"]
    arms = [*ARMS, *checks, *refitted]
    runs = [run_window(w, arms, config, chosen, curves) for w in worlds]
    pooled, out = report(worlds, runs, arms, config, config["cohort_min_ratings"],
                         config["lengths"])  # fmt: skip
    against = {a: pooled.compare(a, BASELINE, primary)
               for a in ("bias", "liked_real", *COMPARED, CONTROL)}  # fmt: skip
    short = {a: {str(h): pooled.compare(a, BASELINE, [h]) for h in config["lengths"]}
             for a in COMPARED}  # fmt: skip
    control = {a: pooled.compare(a, CONTROL, primary) for a in COMPARED}
    limited = {a: {h: c for h, c in by.items() if int(h) in config["criteria"]["short_lengths"]}
               for a, by in short.items()}  # fmt: skip
    out |= {
        "against_favorites": against,
        "against_favorites_by_length": short,
        "against_shuffled": control,
        "verdicts": er.judge_arms({a: against[a] for a in COMPARED}, limited, control,
                               config["criteria"]),
        "by_history": {a: {str(h): pooled.by_history(a, h) for h in (3, 5)} for a in COMPARED},
        "sensitivity": {
            "refitted_curves": {
                a: pooled.compare(f"{a} @refitted", f"{BASELINE} @refitted", primary)
                for a in COMPARED
            },
            "favorites_from_4.5": pooled.compare("favorites_from_fav", BASELINE, primary),
            "combined_favorite_is_5": pooled.compare("combined_fav5", BASELINE, primary),
        },
        "lighter_users": lighter_users(worlds, runs, config),
        "what_to_ask": what_to_ask(worlds, config, chosen),
        "opinions": {
            "share_disliked_of_past": float(np.mean([
                (w.visitors.past[~np.isnan(w.visitors.past)] <= config["dislike"]).mean()
                for w in worlds]))
        },
    }  # fmt: skip
    _save(stage, out)
    passed = [a for a, v in out["verdicts"].items()
              if v["passes_more_accurate"] or v["passes_more_personal"]]  # fmt: skip
    return f"passed: {passed or 'none'}"


def by_window() -> str:
    """Descriptive, added after the results were seen: is the difference the same every year?

    It chooses nothing and is not part of the rules.
    """
    config, chosen = load_config(CONFIG_NAME), _load("selection")["chosen"]
    out = {}
    stages = ["selection", "check", "confirmation"] + (["validation"] if passed_arms() else [])
    for start, _ in [window for stage in stages for window in config["windows"][stage]]:
        world = load_world(start, config)
        run = run_window(world, [BASELINE, *COMPARED], config, chosen)
        pooled = Pooled([world], [run], config["cohort_min_ratings"], config)
        out[start] = {"visitors": pooled.sizes[0]}
        for arm in COMPARED:
            rows = {}
            for name, lengths in {
                "mean": config["primary_lengths"],
                **{str(h): [h] for h in config["lengths"]},
            }.items():
                gap = pooled.per_user(arm, lengths, "ndcg")
                gap = gap - pooled.per_user(BASELINE, lengths, "ndcg")
                samples = pooled.bootstrap.mean(gap)
                rows[name] = {"difference": float(gap.mean()), "interval": er.interval(samples)}
            out[start][arm] = rows
    _save("by_window", out)
    return f"{len(out)} windows"


def lighter_users(worlds, runs, config) -> dict:
    """Everybody who has h ratings, not only the visitors with 20."""
    out = {}
    for h in (1, 3, 5, 10):
        pooled = Pooled(worlds, runs, h, config)
        out[str(h)] = {"visitors": pooled.sizes} | {
            arm: pooled.compare(arm, BASELINE, [h])["ndcg"] for arm in COMPARED
        }
    return out


def what_to_ask(worlds: list[World], config: dict, chosen: dict) -> dict:
    """The same effort: h favorites, or h ratings of any film? The inputs differ on purpose."""
    enough = [np.nansum(w.visitors.past >= config["like"], axis=1) >= 10 for w in worlds]
    settings = config | {"lengths": [1, 3, 5, 10]}
    favorites_only, everything = [], []
    for world, member in zip(worlds, enough, strict=True):
        v = world.visitors
        member = member & (v.num_past >= config["cohort_min_ratings"])
        kept = er.Visitors(v.user_ids[member], v.past[member], v.later[member])
        any_film = replace(world, visitors=kept)
        everything.append((any_film, run_window(any_film, ["ratings"], settings, chosen)))
        # Reveal only liked titles, but judge with the whole past hidden, as for the other arm.
        favorites_only.append(_run_liked_only(any_film, settings))
    groups = np.concatenate([w.visitors.user_ids for w, _ in everything])
    bootstrap = er.PairedBootstrap(groups, **config["bootstrap"])
    out = {"visitors": [len(w.visitors.user_ids) for w, _ in everything]}
    for h in settings["lengths"]:
        rated = np.concatenate([run["ratings", h]["ndcg"] for _, run in everything])
        loved = np.concatenate([run[h] for run in favorites_only])
        gap = loved - rated
        out[str(h)] = {
            "favorites_ndcg": float(loved.mean()), "ratings_ndcg": float(rated.mean()),
            "difference": float(gap.mean()), "interval": er.interval(bootstrap.mean(gap)),
        }  # fmt: skip
    return out


def _run_liked_only(world: World, config: dict) -> dict[int, np.ndarray]:
    visitors = world.visitors
    liked = np.where(visitors.past >= config["like"], visitors.past, np.nan)
    found: dict[int, list] = {h: [] for h in config["lengths"]}
    for draw in range(config["draws"]):
        rng = np.random.default_rng([config["seed"], draw])
        for h, shown in er.reveal(liked, config["lengths"], rng).items():
            evidence = er.favorites(np.where(shown, liked, np.nan), world.levels)
            scores = er.hybrid_scores(world.scorer, evidence)
            row = er.judge(visitors, scores, shown, config["like"], config["k"])
            found[h].append(row["ndcg"])
    return {h: np.mean(values, axis=0) for h, values in found.items()}


def _save(stage: str, result: dict) -> None:
    text = json.dumps(result, indent=1, ensure_ascii=False)
    write_atomically(WORK / f"{stage}.json", lambda path: path.write_text(text + "\n"))


def _load(stage: str) -> dict:
    return json.loads((WORK / f"{stage}.json").read_text())


def passed_arms() -> list[str]:
    verdicts = _load("confirmation")["verdicts"]
    return [a for a, v in verdicts.items()
            if v["passes_more_accurate"] or v["passes_more_personal"]]  # fmt: skip


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--timeout", type=float, default=15, help="minutes allowed per job")
    args = parser.parse_args()
    config = load_config(CONFIG_NAME)
    path = REPO_ROOT / "configs" / f"{CONFIG_NAME}.yaml"
    fingerprint = hashlib.sha256(path.read_bytes()).hexdigest()
    WORK.mkdir(parents=True, exist_ok=True)
    used = WORK / "config.sha256"
    if used.exists() and used.read_text() != fingerprint:
        raise SystemExit("The config changed after the first run. The rules may not change.")
    used.write_text(fingerprint)

    def fits(*stages: str) -> dict:
        windows = [window for stage in stages for window in config["windows"][stage]]
        return {f"fit {start}": (fit_window, (start, end)) for start, end in windows
                if not (WORK / start / "visitors.npz").exists()}  # fmt: skip

    def missing(**stages) -> dict:
        return {name: (job, ()) for name, job in stages.items()
                if not (WORK / f"{name}.json").exists()}  # fmt: skip

    with ExperimentLock(LOCK_PATH):
        run_jobs(
            fits("selection", "check", "confirmation")
            | missing(selection=select, check=check, confirmation=confirm),
            args.timeout,
        )
        stages = ["selection", "check", "confirmation"]
        if passed_arms():
            run_jobs(
                fits("validation") | missing(validation=partial(confirm, "validation")),
                args.timeout,
            )
            stages.append("validation")
        else:
            print("No arm passed: validation is not used.")
        run_jobs(missing(by_window=by_window), args.timeout)
        stages.append("by_window")
    result = {
        "note": "Simulated visitors on past data. The test set was not used.",
        "config_sha256": fingerprint,
        "windows": config["windows"],
        "passed": passed_arms(),
        **{stage: _load(stage) for stage in stages},
    }
    text = json.dumps(result, indent=1, ensure_ascii=False)
    write_atomically(RESULTS, lambda path: path.write_text(text + "\n"))
    print(f"saved {RESULTS.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
