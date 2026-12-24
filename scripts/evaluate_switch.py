"""Should star ratings reach the hybrid only once there are enough of them?

    uv run python scripts/evaluate_switch.py

The rules are in configs/experiments/rating_switch.yaml, written before the first run. One ALS fit
per year, without that year's visitors, then linear algebra on frozen numbers. Finished steps are
kept in data/reports/rating_switch/. Ratings from `data_end` (2017-07-01) on are never read, so
neither validation nor the test set can be touched. The served model is not changed.
"""

import argparse
import hashlib
import json

import numpy as np
import pandas as pd
from evaluate_ratings import WORK as FIRST_WORK
from evaluate_ratings import World, fit_window, load_world

from recsys.compute import ExperimentLock, run_jobs, write_atomically
from recsys.evaluation import beyond_accuracy as lists_metrics
from recsys.evaluation import explicit_ratings as er
from recsys.evaluation import rating_switch as rs
from recsys.pipeline import LOCK_PATH, REPO_ROOT, load_config

CONFIG_NAME = "experiments/rating_switch"
WORK = REPO_ROOT / "data" / "reports" / "rating_switch"
RESULTS = REPO_ROOT / "reports" / "reference" / "rating_switch.json"
BASELINE = "favorites"


def check_windows(config: dict) -> None:
    """The window rules that must hold before any data is read."""
    limit = pd.Timestamp(config["data_end"])
    first_used = min(start for stage in load_config("experiments/explicit_ratings")[
        "windows"].values() for start, _ in stage)  # fmt: skip
    if limit > pd.Timestamp(first_used):
        raise ValueError("data_end must not be later than the first window already used")
    for start, end in config["windows"]:
        if not pd.Timestamp(start) < pd.Timestamp(end) <= limit:
            raise ValueError(f"The window {start} to {end} does not end by data_end")


# --------------------------------------------------------------------------------- one year
def run_year(world: World, config: dict) -> dict:
    """arm -> length -> per draw: metrics (visitors) and lists (visitors x k)."""
    visitors, k, policies = world.visitors, config["k"], config["policies"]
    steps, lengths = config["stability_steps"], config["lengths"]
    results: dict = {}
    replaced = {name: np.full((config["draws"], steps + 1, len(visitors.user_ids)), np.nan)
                for name in policies}  # fmt: skip
    num_favorites = {h: [] for h in lengths}
    for draw in range(config["draws"]):
        rng = np.random.default_rng([config["seed"], draw])
        shown_at = er.reveal(visitors.past, list(range(1, steps + 1)), rng)
        before: dict = {}
        for n in range(1, steps + 1):
            shown = shown_at[n]
            stars = np.where(shown, visitors.past, np.nan)
            weights = {name: rs.rating_weight(rule, shown.sum(axis=1))
                       for name, rule in policies.items()}  # fmt: skip
            liked = rs.probabilities(world.scorer, er.favorites(stars, world.levels))
            rated = rs.probabilities(world.scorer, er.ratings(stars, world.levels))
            scores = {name: rs.blend(liked, rated, w) for name, w in weights.items()}
            enough = visitors.num_past >= n
            for name in policies:
                if n > 1:
                    count = rs.replaced_titles(
                        before[name], scores[name], shown_at[n - 1], shown, k
                    )
                    replaced[name][draw, n] = np.where(enough, count, np.nan)
            before = dict(scores)
            if n not in lengths:
                continue
            # The control and the visitors with few hearts are only needed at the reported lengths.
            mixed = er.shuffle_stars(stars, shown, rng)
            shuffled = rs.probabilities(world.scorer, er.ratings(mixed, world.levels))
            nothing = np.full(stars.shape, np.nan)
            few = rs.at_most(stars, config["few_favorites"], config["like"], rng)
            for name, w in weights.items():
                scores[f"{name}/shuffled"] = rs.blend(liked, shuffled, w)
            for label, hearts in {"none": nothing, "few": few}.items():
                marked = rs.probabilities(world.scorer, er.favorites(hearts, world.levels))
                for name, w in weights.items():
                    scores[f"{name}/{label}"] = rs.blend(marked, rated, w)
            bias = np.tile(world.scorer.artifact.baseline_bias, (len(shown), 1))
            bias_top = er.top_k(bias, shown, k)
            scores["bias"] = bias
            num_favorites[n].append((np.nan_to_num(stars) >= config["like"]).sum(axis=1))
            for arm, values in scores.items():
                top = er.top_k(values, shown, k)
                row = er.judge(visitors, values, shown, config["like"], k)
                row |= er.known_opinions(visitors, top, config["dislike"])
                row["shared"] = er.shared_titles(top, bias_top)
                results.setdefault((arm, n), []).append((row, top))
    return {"runs": results, "replaced": replaced, "num_favorites": num_favorites}


# ----------------------------------------------------------------------------------- pooled
class Years:
    """All years together. One row per visitor and year; NaN where a length is not reached."""

    def __init__(self, worlds: dict[str, World], config: dict) -> None:
        self.config, self.starts = config, list(worlds)
        self.worlds = list(worlds.values())
        self.data = [run_year(world, config) for world in self.worlds]
        self.size = [len(w.visitors.user_ids) for w in self.worlds]
        self.year = np.repeat(np.arange(len(self.worlds)), self.size)
        self.users = np.concatenate([w.visitors.user_ids for w in self.worlds])
        self.num = np.concatenate([w.visitors.num_past for w in self.worlds])
        self.bootstrap = er.PairedBootstrap(self.users, **config["bootstrap"])

    def values(self, arm: str, h: int, name: str) -> np.ndarray:
        """draws x rows."""
        table = np.concatenate([
            np.stack([row[name] for row, _ in year["runs"][arm, h]]) for year in self.data
        ], axis=1).astype(float)  # fmt: skip
        return np.where(self.num >= h, table, np.nan)

    def per_row(self, arm: str, lengths: list[int], name: str) -> np.ndarray:
        """Mean over the draws and over the lengths a visitor reaches (NaN: none)."""
        table = np.stack([self.values(arm, h, name).mean(axis=0) for h in lengths])
        reached = ~np.isnan(table)
        total = np.where(reached, table, 0).sum(axis=0)
        return np.where(reached.any(axis=0), total / np.maximum(reached.sum(axis=0), 1), np.nan)

    def mean(self, values: np.ndarray, rows: np.ndarray | None = None) -> dict:
        used = ~np.isnan(values) if rows is None else ~np.isnan(values) & rows
        if not used.any():
            return {"visitors": 0}
        top = np.where(used, values, 0)
        samples = self.bootstrap.ratio(top, used.astype(float))
        return {
            "visitors": int(used.sum()),
            "difference": float(top.sum() / used.sum()),
            "interval": er.interval(samples),
            "p": er.p_value(samples),
        }

    # Lists of different years have different films, so distances are within a year.
    def distances(self, arm: str, h: int, year: int) -> np.ndarray:
        world = self.worlds[year]
        member = world.visitors.num_past >= h
        lists = [top[member] for _, top in self.data[year]["runs"][arm, h]]
        return np.mean([lists_metrics.jaccard_distances(x, world.num_films) for x in lists], axis=0)

    def cells(self, lengths: list[int]) -> list[tuple[int, int, np.ndarray]]:
        """(year, length, rows) with enough people to compare lists."""
        out = []
        for year in range(len(self.worlds)):
            for h in lengths:
                rows = np.flatnonzero((self.year == year) & (self.num >= h))
                if len(rows) >= self.config["window_rules"]["min_visitors"]:
                    out.append((year, h, rows))
        return out

    def personalization(self, arm: str, lengths: list[int]) -> float:
        cells = self.cells(lengths)
        values = [lists_metrics.mean_pairwise(self.distances(arm, h, y)) for y, h, _ in cells]
        return float(np.average(values, weights=[len(rows) for *_, rows in cells]))

    def personalization_gap(self, arm: str, other: str, lengths: list[int]) -> dict:
        total, size = np.zeros(len(self.bootstrap)), 0
        weights = np.array(
            [self.bootstrap.row_weights(i) for i in range(len(self.bootstrap))], dtype=np.float32
        )
        for year, h, rows in self.cells(lengths):
            gap = self.distances(arm, h, year) - self.distances(other, h, year)
            np.fill_diagonal(gap, 0)
            w = weights[:, rows]
            pairs = w.sum(axis=1) ** 2 - (w**2).sum(axis=1)
            total += len(rows) * ((w @ gap.astype(np.float32)) * w).sum(axis=1) / pairs
            size += len(rows)
        point = self.personalization(arm, lengths) - self.personalization(other, lengths)
        return {"difference": point, "interval": er.interval(total / size)}

    def compare(self, arm: str, other: str, lengths: list[int]) -> dict:
        out = {
            name: self.mean(self.per_row(arm, lengths, name) - self.per_row(other, lengths, name))
            for name in ("ndcg", "recall", "shared")
        }
        shares = []
        for one in (arm, other):
            top, bottom = (np.nan_to_num(self.per_row(one, lengths, n))
                           for n in ("disliked", "known"))  # fmt: skip
            shares.append((top.sum() / bottom.sum(), self.bootstrap.ratio(top, bottom)))
        out["disliked"] = {
            "difference": float(shares[0][0] - shares[1][0]),
            "interval": er.interval(shares[0][1] - shares[1][1]),
        }
        out["personalization"] = self.personalization_gap(arm, other, lengths)
        return out

    def table(self, arm: str, lengths: list[int]) -> dict:
        cells = self.cells(lengths)
        sizes, parts = [len(rows) for *_, rows in cells], []
        for year, h, _ in cells:
            world = self.worlds[year]
            member = world.visitors.num_past >= h
            for_draws = []
            for _, top in self.data[year]["runs"][arm, h]:
                lists = top[member]
                first = np.bincount(lists[:, 0], minlength=world.num_films) / len(lists)
                for_draws.append([
                    lists_metrics.coverage(lists, world.num_films),
                    lists_metrics.intra_list_diversity(lists, world.scorer.artifact.content).mean(),
                    first.max(),
                ])  # fmt: skip
            parts.append(np.mean(for_draws, axis=0))
        coverage, diversity, first = np.average(parts, axis=0, weights=sizes)
        known, disliked = (np.nansum(self.per_row(arm, lengths, n)) for n in ("known", "disliked"))
        return {
            "visitors": int((~np.isnan(self.per_row(arm, lengths, "ndcg"))).sum()),
            "ndcg_at_5": float(np.nanmean(self.per_row(arm, lengths, "ndcg"))),
            "recall_at_5": float(np.nanmean(self.per_row(arm, lengths, "recall"))),
            "personalization": self.personalization(arm, lengths),
            "coverage": float(coverage),
            "diversity": float(diversity),
            "same_first_title": float(first),
            "shared_with_bias": float(np.nanmean(self.per_row(arm, lengths, "shared"))),
            "disliked_share": float(disliked / known),
        }

    def by_favorites(self, arm: str, h: int) -> dict:
        """arm − favorites, by how many liked titles are among the h."""
        gap = self.values(arm, h, "ndcg") - self.values(BASELINE, h, "ndcg")
        count = np.concatenate([np.stack(y["num_favorites"][h]) for y in self.data], axis=1)
        few = self.config["few_favorites"]
        groups = {"0": count == 0, f"1-{few}": (count > 0) & (count <= few), "more": count > few}
        out = {}
        for name, group in groups.items():
            used = group & ~np.isnan(gap)
            if used.sum() < 100:
                continue
            top, bottom = np.where(used, gap, 0).sum(axis=0), used.sum(axis=0).astype(float)
            out[name] = {
                "share": float(used.sum() / (~np.isnan(gap)).sum()),
                "visitors": int((bottom > 0).sum()),
                "difference": float(top.sum() / bottom.sum()),
                "interval": er.interval(self.bootstrap.ratio(top, bottom)),
            }
        return out

    def replaced(self, name: str) -> dict:
        """n -> titles replaced by the n-th rating, and the share who got a new first title."""
        table = np.concatenate([year["replaced"][name] for year in self.data], axis=2)
        out = {}
        for n in range(2, self.config["stability_steps"] + 1):
            step = table[:, n]
            used = ~np.isnan(step[0])
            row = self.mean(np.where(used, step.mean(axis=0), np.nan))
            out[str(n)] = {
                "visitors": row["visitors"], "replaced": row["difference"],
                "interval": row["interval"],
                "share_unchanged": float((step[:, used] < 0.5).mean()),
                "share_3_or_more": float((step[:, used] > 2.5).mean()),
            }  # fmt: skip
        return out


# ------------------------------------------------------------------------------------- jobs
def evaluate() -> str:
    config = load_config(CONFIG_NAME)
    worlds, reach = {}, {}
    for start, _ in config["windows"]:
        world = load_world(start, config, WORK)
        v = world.visitors
        unseen = world.num_films - v.num_past
        keep = unseen >= config["min_unseen_films"]
        reach[start] = {
            "films": world.num_films, "visitors": len(keep), "kept": int(keep.sum()),
            "median_unseen": float(np.median(unseen[keep])),
            **{f"reach_{h}": int((v.num_past >= h).sum()) for h in config["lengths"]},
            **{f"kept_{h}": int((keep & (v.num_past >= h)).sum()) for h in config["lengths"]},
        }  # fmt: skip
        kept = er.Visitors(v.user_ids[keep], v.past[keep], v.later[keep])
        worlds[start] = World(world.scorer, kept, world.levels, world.titles)
    years = Years(worlds, config)
    policies, judged = list(config["policies"]), config["judged_on"]
    reference = [p for p in policies if p != BASELINE]

    cells = {name: years.compare(name, BASELINE, lengths) for name, lengths in judged.items()}
    adjusted = er.holm({name: cell["ndcg"]["p"] for name, cell in cells.items()})
    replaced = {name: years.replaced(name) for name in policies}
    verdicts, by_window = {}, {}
    for name, lengths in judged.items():
        gap = years.per_row(name, lengths, "ndcg") - years.per_row(BASELINE, lengths, "ndcg")
        control = years.per_row(name, lengths, "ndcg") - years.per_row(
            f"{name}/shuffled", lengths, "ndcg"
        )
        cells[name]["against_shuffled"] = years.mean(control)
        by_window[name] = {
            start: years.mean(gap, years.year == i) for i, start in enumerate(years.starts)
        }
        short = {
            str(h): years.mean(
                years.per_row(name, [h], "ndcg") - years.per_row(BASELINE, [h], "ndcg")
            )["difference"]
            for h in config["criteria"]["short_lengths"]
        }
        rule = config["policies"][name]
        steps = [str(rule["threshold"])] if rule["kind"] == "hard" else list(replaced[name])
        worst = max(replaced[name][n]["replaced"] for n in steps)
        verdicts[name] = rs.judge_policy(
            cells[name], short, by_window[name], worst, adjusted[name], config
        ) | {"replaced_at_threshold": worst, "short": short}  # fmt: skip

    first = set()
    for path in FIRST_WORK.glob("*/visitors.npz"):  # only the user ids are read
        first |= set(np.load(path)["user_ids"].tolist())
    new = ~np.isin(years.users, list(first))
    result = {
        "reach": reach,
        "arms": {
            arm: {str(h): years.table(arm, [h]) for h in config["lengths"]}
            for arm in ["bias", *policies, "ratings/shuffled"]
        },
        "judged_cell": {
            arm: years.table(arm, judged["hard_10"])
            for arm in ["bias", *policies, "hard_10/shuffled", "soft_20/shuffled"]
        },
        "against_favorites": cells,
        "against_favorites_by_length": {
            arm: {str(h): years.compare(arm, BASELINE, [h]) for h in config["lengths"]}
            for arm in reference
        },
        "soft_against_ratings": years.compare("soft_20", "ratings", judged["soft_20"]),
        "by_window": by_window,
        "verdicts": verdicts,
        "stability": replaced,
        "by_number_of_favorites": {
            arm: {str(h): years.by_favorites(arm, h) for h in (3, 5, 10, 20)}
            for arm in ("ratings", "soft_20")
        },
        "few_marked": {
            label: {
                arm: {
                    str(h): years.compare(f"{arm}/{label}", f"{BASELINE}/{label}", [h])
                    for h in (3, 5, 10, 20)
                }
                for arm in ("ratings", "soft_20")
            }
            for label in ("none", "few")
        },
        "visitors_not_in_first_experiment": {
            name: years.mean(
                years.per_row(name, lengths, "ndcg") - years.per_row(BASELINE, lengths, "ndcg"), new
            )
            for name, lengths in judged.items()
        },
    }
    _save(WORK / "evaluate.json", result)
    passed = [n for n, v in verdicts.items()
              if v["passes_more_accurate"] or v["passes_more_personal"]]  # fmt: skip
    return f"{len(years.users)} visitors, passed: {passed or 'none'}"


def _save(path, result: dict) -> None:
    text = json.dumps(result, indent=1, ensure_ascii=False)
    write_atomically(path, lambda target: target.write_text(text + "\n"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--timeout", type=float, default=15, help="minutes allowed per job")
    args = parser.parse_args()
    config = load_config(CONFIG_NAME)
    check_windows(config)
    path = REPO_ROOT / "configs" / f"{CONFIG_NAME}.yaml"
    fingerprint = hashlib.sha256(path.read_bytes()).hexdigest()
    WORK.mkdir(parents=True, exist_ok=True)
    used = WORK / "config.sha256"
    if used.exists() and used.read_text() != fingerprint:
        raise SystemExit("The config changed after the first run. The rules may not change.")
    used.write_text(fingerprint)
    jobs = {
        f"fit {start}": (fit_window, (start, end, CONFIG_NAME, WORK))
        for start, end in config["windows"] if not (WORK / start / "visitors.npz").exists()
    }  # fmt: skip
    if not (WORK / "evaluate.json").exists():
        jobs["evaluate"] = (evaluate, ())
    with ExperimentLock(LOCK_PATH):
        run_jobs(jobs, args.timeout)
    result = json.loads((WORK / "evaluate.json").read_text())
    note = "Simulated visitors, ratings before 2017-07. Validation and test were not used."
    _save(RESULTS, {"note": note, "config_sha256": fingerprint} | result)
    print(f"saved {RESULTS.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
