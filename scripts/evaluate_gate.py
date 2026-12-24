"""Does a gate between the fixed hybrid and the Two-Tower beat the fixed hybrid alone?

    uv run python scripts/evaluate_gate.py          # fits are cached, one at a time

All rules are in configs/experiments/gated_hybrid.yaml, written before the first run:
A. selection window:    fit the Two-Tower's calibration curve and choose the gate.
B. confirmation window: apply it unchanged. If any criterion fails, the experiment ends here.
C. regression window, then one validation run: only reached if the stage before passed.
Models are refit monthly on earlier ratings, as in evaluate_rolling.py. The test set is never read.

The fixed hybrid is the one of configs/hybrid.yaml. Its settings, and the design of the Two-Tower,
were chosen on window B, so window B flatters both parts; the gate itself never saw it.
"""

import argparse
import itertools
import json
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd
from evaluate_picks import PICKS, replace_by_picks

from recsys.compute import ExperimentLock, run_jobs, write_atomically
from recsys.evaluation.hybrid_tuning import (
    RequestScores,
    blended_scores,
    ndcg_per_request,
    score_requests,
)
from recsys.evaluation.metrics import ndcg_at_k
from recsys.evaluation.rolling import bucket_labels, clustered_bootstrap, clustered_difference
from recsys.models.calibration import PlattCalibrator, calibration_error, fit_platt
from recsys.models.gated_hybrid import Gate, GatedHybrid, gated_scores
from recsys.models.hybrid import HybridWeights, z_scores
from recsys.pipeline import (
    LOCK_PATH,
    REPO_ROOT,
    film_vectors_by_movie_id,
    load_calibrators,
    load_config,
    load_ratings_and_catalog,
    make_hybrid_components,
    make_hybrids,
    make_two_tower,
    release_dates_by_movie_id,
    rolling_steps,
)

REPORTS = REPO_ROOT / "data" / "reports"
OUTPUT_DIR = REPORTS / "gated_hybrid"
RESULTS_PATH = REPO_ROOT / "reports" / "reference" / "gated_hybrid.json"
# Hybrid scores of these windows were already saved by tune_hybrid.py and evaluate_rolling.py.
SAVED_HYBRID_SCORES = {
    "tuning": "hybrid_tuning/step_{:02d}.npz",
    "validation": "rolling/step_{:02d}_scores.npz",
}
K = 5


# --------------------------------------------------------------------------- one month, cached
def hybrid_path(window: str, number: int) -> Path:
    saved = SAVED_HYBRID_SCORES.get(window)
    if saved and (REPORTS / saved.format(number)).exists():
        return REPORTS / saved.format(number)
    return OUTPUT_DIR / f"{window}_{number:02d}_hybrid.npz"


def two_tower_path(window: str, number: int) -> Path:
    return OUTPUT_DIR / f"{window}_{number:02d}_two_tower.npz"


def run_step(window: str, number: int) -> str:
    """Fit what is missing for one month and save the scores of every request."""
    ratings, catalog = load_ratings_and_catalog()
    release_dates = release_dates_by_movie_id(catalog)
    step = rolling_steps(ratings, release_dates, window, only=number)[0]
    path = hybrid_path(window, number)
    if not path.exists():
        components = make_hybrid_components(
            film_vectors_by_movie_id(catalog), load_config("evaluation")["relevant_rating"]
        )
        components.fit(step.history)
        arrays = vars(score_requests(components, step, release_dates))
        write_atomically(path, lambda p: np.savez_compressed(p, **arrays))
    model = make_two_tower(catalog, load_config("two_tower"))
    model.fit(step.history)
    counts = step.history.groupby("movie_id").size()
    rated = counts.reindex(model.movie_ids, fill_value=0).to_numpy() > 0
    z = np.array([z_scores(model.scores(r.user_id), rated) for r in step.requests])
    users = np.array([r.user_id for r in step.requests])
    write_atomically(
        two_tower_path(window, number), lambda p: np.savez_compressed(p, z=z, user_ids=users)
    )
    return f"{window} {step.start.date()}: {len(users)} requests"


def load_window(window: str, timeout: float) -> tuple[RequestScores, np.ndarray]:
    """Scores of all requests of a window; fits the months that are not saved yet."""
    limits = load_config("rolling")["windows"][window]
    months = len(pd.date_range(limits["start"], limits["end"], freq="MS")) - 1
    missing = [
        n
        for n in range(months)
        if not (two_tower_path(window, n).exists() and hybrid_path(window, n).exists())
    ]
    if missing:
        run_jobs({f"{window} {n:02d}": (run_step, (window, n)) for n in missing}, timeout)
    names, parts, z = RequestScores.__dataclass_fields__, [], []
    for n in range(months):
        saved, tower = np.load(hybrid_path(window, n)), np.load(two_tower_path(window, n))
        if not np.array_equal(saved["user_ids"], tower["user_ids"]):
            raise AssertionError(f"{window} {n}: the two files hold different requests")
        parts.append(RequestScores(**{name: saved[name] for name in names}))
        z.append(tower["z"])
    return RequestScores.concatenate(parts), np.concatenate(z)


# ------------------------------------------------------------------------ choosing and judging
def planned_gates(grid: dict) -> list[Gate]:
    """Every different gate of the grid; g_max 0 counts once."""
    gates = [
        Gate(g, u, i) for g, u, i in itertools.product(grid["g_max"], grid["c_u"], grid["c_i"])
    ]
    return [Gate(0.0), *(gate for gate in gates if gate.g_max > 0)]


def choose_gate(
    ndcg: dict[Gate, np.ndarray], user_ids: np.ndarray, forms: list[str]
) -> tuple[dict[str, Gate], str]:
    """Best gate per form, and the simplest form within one standard error of the best of all."""
    best = {
        form: max((g for g in ndcg if g.form == form), key=lambda g: ndcg[g].mean())
        for form in forms
    }
    top = max(best.values(), key=lambda g: ndcg[g].mean())
    for form in forms:
        behind, error = clustered_difference(ndcg[top], ndcg[best[form]], user_ids)
        if behind <= error:
            return best, form
    raise AssertionError("the best gate is always within its own error")


def judge(
    chosen_form: str,
    against_fixed: dict,
    against_constant: dict,
    cold_recall: dict,
    picks: dict | None,
    criteria: dict,
) -> dict[str, bool]:
    """The acceptance criteria of the config, one named answer each."""
    checks = {
        "better than the fixed hybrid": bool(
            against_fixed["difference"]
            >= criteria["min_standard_errors"] * against_fixed["standard_error"]
            and against_fixed["interval"][0] > 0
        ),
        "better than a constant gate": bool(
            chosen_form not in ("fixed", "constant") and against_constant["interval"][0] > 0
        ),
        "new films still recommended": bool(
            cold_recall["difference"] >= -criteria["max_cold_recall_drop"]
        ),
    }
    if picks is not None:
        checks["not worse with few picks"] = bool(picks["difference"] >= 0)
    return checks


def compare(a: np.ndarray, b: np.ndarray, users: np.ndarray, weight=None) -> dict:
    """Paired difference of two per-request arrays (or of two recalls, with weight = liked)."""
    settings = load_config("experiments/gated_hybrid")["bootstrap"]
    weight = np.ones(len(a)) if weight is None else weight
    if len(np.unique(users)) < 2:  # a nearly empty bucket: no spread to measure
        nan = float("nan")
        difference = float((a - b).sum() / weight.sum())
        return {"difference": difference, "interval": (nan, nan), "standard_error": nan}
    result = {
        "difference": float((a - b).sum() / weight.sum()) if weight.sum() else float("nan"),
        "interval": clustered_bootstrap(a - b, weight, users, **settings),
    }
    if np.all(weight == 1):
        result["standard_error"] = clustered_difference(a, b, users)[1]
    return result


# --------------------------------------------------------------------------------- one window
class Window:
    """All models on the same requests: scores, NDCG@5 and hits per film."""

    def __init__(self, scores: RequestScores, z: np.ndarray, curve: PlattCalibrator) -> None:
        self.scores, self.z, self.curve = scores, z, curve
        config = load_config("hybrid")
        self.hybrid = blended_scores(
            scores, load_calibrators(config), HybridWeights(**config["fixed"])
        )

    def total(self, gate: Gate) -> np.ndarray:
        s = self.scores
        return gated_scores(self.hybrid, self.z, s.user_counts, s.item_counts, self.curve, gate)

    def ndcg(self, total: np.ndarray) -> np.ndarray:
        return ndcg_per_request(total, self.scores, K)

    def hits(self, total: np.ndarray) -> np.ndarray:
        """Requests x films: liked and in the top K."""
        order = np.argsort(-np.where(self.scores.eligible, total, -np.inf), axis=1, kind="stable")[
            :, :K
        ]
        shown = np.zeros(total.shape, dtype=bool)
        np.put_along_axis(shown, order, True, axis=1)
        return shown & self.scores.liked

    def report(self, best: dict[str, Gate], chosen: str, config: dict) -> dict:
        """Everything that is printed, drawn and saved about a window."""
        s, users = self.scores, self.scores.user_ids
        totals = {form: self.total(gate) for form, gate in best.items()}
        totals["two_tower"] = self.z
        ndcg = {name: self.ndcg(total) for name, total in totals.items()}
        hits = {name: self.hits(total) for name, total in totals.items()}
        user_edges, item_edges = config["user_count_buckets"], config["item_count_buckets"]
        user_bucket = np.searchsorted(user_edges, s.user_counts[:, 0], side="right")
        item_bucket = np.searchsorted(item_edges, s.item_counts, side="right")
        user_labels = ["5-9", *bucket_labels(user_edges)[1:]]
        by_user, by_item = {}, {}
        for b, label in enumerate(user_labels):
            rows = user_bucket == b
            if rows.any():
                by_user[label] = {"requests": int(rows.sum())} | {
                    name: {"ndcg": float(ndcg[name][rows].mean())}
                    | compare(ndcg[name][rows], ndcg["fixed"][rows], users[rows])
                    for name in totals
                }
        for b, label in enumerate(bucket_labels(item_edges)):
            inside = (item_bucket == b) & s.liked
            liked = inside.sum(axis=1)
            if liked.sum():
                count = {name: (hits[name] & inside).sum(axis=1) for name in totals}
                by_item[label] = {"liked": int(liked.sum())} | {
                    name: {"recall": float(count[name].sum() / liked.sum())}
                    | compare(count[name], count["fixed"], users, liked)
                    for name in totals
                }
        return {
            "requests": len(users),
            "users": len(np.unique(users)),
            "models": {
                name: {"ndcg": float(ndcg[name].mean())}
                | {"against_fixed": compare(ndcg[name], ndcg["fixed"], users)}
                | {"against_constant": compare(ndcg[name], ndcg["constant"], users)}
                for name in totals
            },
            "chosen_form": chosen,
            "by_user_history": by_user,
            "by_film_ratings": by_item,
        }


# --------------------------------------------------------------------- users with a few picks
def run_picks(window: str, curve: PlattCalibrator, gates: dict[str, Gate], path: Path) -> None:
    """Onboarding as in evaluate_picks.py, on a window instead of validation: users known at its
    start are replaced by 1, 3 or 5 films they had liked; hits are what they liked in the window
    among films released before it."""
    relevant_rating = load_config("evaluation")["relevant_rating"]
    ratings, catalog = load_ratings_and_catalog()
    release_dates = release_dates_by_movie_id(catalog)
    steps = rolling_steps(ratings, release_dates, window)
    start, history = steps[0].start, steps[0].history
    released = set(release_dates.index[release_dates < start])
    relevant: dict[int, set[int]] = {}
    for step in steps:
        for request in step.requests:
            relevant.setdefault(request.user_id, set()).update(request.liked & released)
    num_liked = history[history["rating"] >= relevant_rating].groupby("user_id").size()
    users = sorted(u for u, m in relevant.items() if m and num_liked.get(u, 0) >= max(PICKS))
    rated = history[history["user_id"].isin(users)].groupby("user_id")["movie_id"].agg(set)
    table, pseudo_ids = replace_by_picks(history, users, PICKS, relevant_rating)

    hybrid = make_hybrids(
        make_hybrid_components(film_vectors_by_movie_id(catalog), relevant_rating)
    )["Hybrid (fixed)"]
    hybrid.fit(table)
    two_tower = make_two_tower(catalog, load_config("two_tower"))
    two_tower.fit(table)
    arrays = {"user_ids": np.array(users)}
    for form, gate in gates.items():
        model = GatedHybrid(hybrid, two_tower, curve, gate)  # both are fitted
        for n in PICKS:
            ndcg = []
            for user in users:
                ranking = [i.movie_id for i in model.recommend(pseudo_ids[user, n], len(catalog))]
                allowed = [m for m in ranking if m in released and m not in rated[user]]
                ndcg.append(ndcg_at_k(allowed, relevant[user], K))
            arrays[f"{form}_{n}"] = np.array(ndcg)
    write_atomically(path, lambda p: np.savez_compressed(p, **arrays))


def report_picks(path: Path, forms: list[str]) -> dict:
    saved = np.load(path)
    users = saved["user_ids"]
    return {"users": len(users)} | {
        str(n): {
            form: {"ndcg": float(saved[f"{form}_{n}"].mean())}
            | compare(saved[f"{form}_{n}"], saved[f"fixed_{n}"], users)
            for form in forms
        }
        for n in PICKS
    }


# ------------------------------------------------------------------------------------- output
def show(title: str, report: dict) -> None:
    print(f"\n{title}: {report['requests']:,} requests, {report['users']:,} users")
    print("NDCG@5, difference [95% bootstrap interval, clustered by user]")
    rows = {
        name: {
            "ndcg@5": round(m["ndcg"], 4),
            "minus fixed hybrid": _text(m["against_fixed"]),
            "minus constant gate": _text(m["against_constant"]),
        }
        for name, m in report["models"].items()
    }
    print(pd.DataFrame(rows).T.to_string())
    for key, metric, size in (
        ("by_user_history", "ndcg", "requests"),
        ("by_film_ratings", "recall", "liked"),
    ):
        print(f"\n{metric}@5 {key.replace('_', ' ')}:")
        table = {
            label: {size: b[size]}
            | {name: f"{b[name][metric]:.3f}" for name in report["models"]}
            | {"chosen - fixed": _text(b[report["chosen_form"]])}
            for label, b in report[key].items()
        }
        print(pd.DataFrame(table).T.to_string())


def _text(c: dict) -> str:
    return f"{c['difference']:+.4f} [{c['interval'][0]:+.4f}, {c['interval'][1]:+.4f}]"


def save(results: dict) -> None:
    write_atomically(
        RESULTS_PATH, lambda p: p.write_text(json.dumps(_rounded(results), indent=1) + "\n")
    )


def _rounded(value):
    if isinstance(value, dict):
        return {k: _rounded(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_rounded(v) for v in value]
    if isinstance(value, float):
        return None if np.isnan(value) else round(value, 5)  # JSON has no NaN
    return value


def run(timeout: float) -> None:
    config = load_config("experiments/gated_hybrid")
    windows, forms, criteria = config["windows"], config["forms"], config["criteria"]

    # A: calibration curve and choice of the gate.
    scores, z = load_window(windows["selection"], timeout)
    rated = scores.eligible & (scores.item_counts > 0)
    curve = fit_platt(z[rated], scores.liked[rated])
    selection = Window(scores, z, curve)
    ndcg = {g: selection.ndcg(selection.total(g)) for g in planned_gates(config["grid"])}
    best, chosen = choose_gate(ndcg, scores.user_ids, forms)
    results = {
        "curve": asdict(curve),
        "grid": [asdict(g) | {"ndcg": float(v.mean())} for g, v in ndcg.items()],
        "best_gates": {form: asdict(gate) for form, gate in best.items()},
        "chosen_form": chosen,
        "selection": selection.report(best, chosen, config),
    }
    save(results)
    print(f"\nTwo-Tower curve: slope {curve.slope:+.3f}, intercept {curve.intercept:+.3f}")
    print(f"Best 8 of {len(ndcg)} gates:")
    print(pd.DataFrame(results["grid"]).nlargest(8, "ndcg").round(4).to_string(index=False))
    for form, gate in best.items():
        print(f"  {form:9s} {gate}{'   <- chosen' if form == chosen else ''}")
    show("A, selection", results["selection"])

    # B, C, validation: the gate is frozen; every stage must pass before the next one starts.
    results["verdict"] = "accepted"
    for stage in ("confirmation", "regression", "final"):
        scores, z = load_window(windows[stage], timeout)
        window = Window(scores, z, curve)
        report = window.report(best, chosen, config)
        rated = scores.eligible & (scores.item_counts > 0)
        report["two_tower_calibration_error"] = calibration_error(
            curve(z[rated]), scores.liked[rated]
        )
        picks = None
        if stage == "confirmation":
            path = OUTPUT_DIR / f"{windows[stage]}_picks.npz"
            if not path.exists():
                run_jobs({"picks": (run_picks, (windows[stage], curve, best, path))}, timeout)
            report["picks"] = report_picks(path, forms)
            picks = report["picks"][str(criteria["guard_picks"])][chosen]
        fixed_gain = report["models"][chosen]["against_fixed"]
        if stage == "regression":
            checks = {
                "no loss on established films": bool(
                    fixed_gain["difference"] >= -criteria["max_regression"]
                    and fixed_gain["interval"][1] >= 0
                )
            }
        else:
            checks = judge(
                chosen,
                fixed_gain,
                report["models"][chosen]["against_constant"],
                report["by_film_ratings"]["0"][chosen],
                picks,
                criteria,
            )
            if stage == "final":
                del checks["better than a constant gate"]
        results[stage] = report | {"checks": checks}
        show(stage.capitalize(), report)
        if picks is not None:
            print(f"\nSimulated users with few picks ({report['picks']['users']} users), NDCG@5:")
            for n in PICKS:
                row = report["picks"][str(n)]
                print(f"  {n}: " + "  ".join(f"{f} {row[f]['ndcg']:.4f}" for f in forms))
                print(f"     chosen - fixed {_text(row[chosen])}")
        print("\nCriteria:")
        for name, passed in checks.items():
            print(f"  {'PASS' if passed else 'FAIL'}  {name}")
        if not all(checks.values()):
            results["verdict"] = f"rejected at {stage}"
            break
        save(results)
    save(results)
    print(f"\nVerdict: {results['verdict']}. Saved to {RESULTS_PATH.relative_to(REPO_ROOT)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--timeout", type=float, default=20, help="minutes allowed per month")
    args = parser.parse_args()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with ExperimentLock(LOCK_PATH):
        run(args.timeout)


if __name__ == "__main__":
    main()
