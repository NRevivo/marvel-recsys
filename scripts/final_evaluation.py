"""The final evaluation: every model, once, on data that no choice was made with.

    uv run python scripts/final_evaluation.py --freeze         # hash configs, code and data
    uv run python scripts/final_evaluation.py --rehearsal      # the same run on validation
    uv run python scripts/final_evaluation.py --run-test-once  # the test set

The protocol is in configs/final/protocol.yaml and explained in docs/FINAL_EVALUATION.md. This is
the only script that scores the test set. It refuses to when a frozen file changed, when code is
not committed, when the rehearsal did not pass on these exact files, or when a test result exists.
Nothing is printed or saved as a result before every model is done.

Writes reports/reference/final_{rehearsal,test}.json (averages, committed) and
data/reports/final_{rehearsal,test}/users.parquet (one row per user, for the analysis afterwards, so
that it needs no second run).
"""

import argparse
import json
import pickle
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from recsys.compute import ExperimentLock, run_jobs, write_atomically
from recsys.evaluation.evaluator import evaluate_rating_prediction, evaluate_scenarios
from recsys.evaluation.final import changed_files, compare, fingerprint, judge, window_data
from recsys.evaluation.metrics import ndcg_at_k
from recsys.pipeline import (
    LOCK_PATH,
    RATING_MODELS,
    REPO_ROOT,
    SCENARIOS,
    AlreadyFitted,
    build_models,
    load_config,
    release_dates_by_movie_id,
)

FROZEN_PATH = REPO_ROOT / "configs" / "final" / "frozen.json"
MANIFEST_PATH = REPO_ROOT / "artifacts" / "hybrid-2022-07-01" / "manifest.json"


def result_path(run: str) -> Path:
    return REPO_ROOT / "reports" / "reference" / f"final_{run}.json"


def main() -> None:
    parser = argparse.ArgumentParser()
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--freeze", action="store_true")
    action.add_argument("--rehearsal", action="store_true")
    action.add_argument("--run-test-once", action="store_true")
    parser.add_argument("--resume", action="store_true", help="after a crash: keep fitted models")
    parser.add_argument("--timeout", type=float, default=90, help="minutes allowed in total")
    args = parser.parse_args()

    protocol = load_config("final/protocol")
    now = fingerprint(REPO_ROOT, protocol["frozen"])
    if args.freeze:
        freeze(now)
        return
    if not FROZEN_PATH.exists():
        raise SystemExit("Run --freeze first")
    if changed := changed_files(FROZEN_PATH, now):
        raise SystemExit(f"Changed since the freeze: {changed}")
    run = "rehearsal" if args.rehearsal else "test"
    if run == "test":
        check_test_may_run()
    with ExperimentLock(LOCK_PATH):  # one process, at most 2 cores, see recsys/compute.py
        run_jobs({f"final {run}": (evaluate_window, (run, args.resume))}, args.timeout)


def freeze(now: dict[str, str]) -> None:
    if result_path("test").exists():
        raise SystemExit("The test set has been scored: nothing can be frozen again")
    frozen = {"frozen_at": datetime.now(UTC).isoformat(timespec="seconds"), "files": now}
    FROZEN_PATH.write_text(json.dumps(frozen, indent=1) + "\n")
    print(f"Froze {len(now)} files in {FROZEN_PATH.relative_to(REPO_ROOT)}")


def check_test_may_run() -> None:
    if result_path("test").exists():
        raise SystemExit("The test set has been scored already. It is scored once")
    rehearsal = result_path("rehearsal")
    frozen_at = json.loads(FROZEN_PATH.read_text())["frozen_at"]
    if not rehearsal.exists() or json.loads(rehearsal.read_text())["frozen_at"] != frozen_at:
        raise SystemExit("Run --rehearsal on the frozen files first")
    if not json.loads(rehearsal.read_text())["reproduced"]:
        raise SystemExit("The rehearsal did not reproduce the validation results")
    status = ["git", "-C", str(REPO_ROOT), "status", "--porcelain", "--untracked-files=no"]
    committed = ["git", "-C", str(REPO_ROOT), "ls-files", "--error-unmatch", str(FROZEN_PATH)]
    if subprocess.check_output(status) or subprocess.run(committed, capture_output=True).returncode:
        raise SystemExit("Commit everything first: the result must belong to one commit")


def evaluate_window(run: str, resume: bool) -> None:
    protocol, eval_config = load_config("final/protocol"), load_config("evaluation")
    window = protocol["windows"][run]
    ratings, catalog = load_window(window)
    release_dates = release_dates_by_movie_id(catalog)
    data = {
        name: window_data(ratings, release_dates, window, load_config("data"), availability)
        for name, availability in SCENARIOS.items()
    }
    history, target = data["T0"].history, data["T0"].target
    assert history.equals(data["T1"].history)  # so every model is fitted once
    print(f"History: {len(history):,} ratings, {history['user_id'].nunique():,} users", flush=True)
    if run == "test":
        check_same_history_as_the_app(history)

    folder = REPO_ROOT / "data" / "reports" / f"final_{run}"
    checkpoints = folder / "unfinished"
    if not resume:
        shutil.rmtree(checkpoints, ignore_errors=True)
    checkpoints.mkdir(parents=True, exist_ok=True)
    reports, rating_errors = {}, {}
    models = build_models(catalog, eval_config["relevant_rating"])
    for number, (name, make_model) in enumerate(models.items(), start=1):
        checkpoint = checkpoints / f"{number:02d}.pkl"
        if not checkpoint.exists():
            print(f"{name} ({number}/{len(models)})", flush=True)
            model = make_model()
            model.fit(history)
            fitted = AlreadyFitted(model)
            saved = {
                scenario: evaluate_scenarios(
                    fitted,
                    history,
                    scenario_data.target,
                    set(scenario_data.candidate_movie_ids),
                    eval_config["ks"],
                    eval_config["relevant_rating"],
                    scenario_data.unavailable_movie_ids,
                )
                for scenario, scenario_data in data.items()
            }
            limits = eval_config["rating_min"], eval_config["rating_max"]
            errors = (
                evaluate_rating_prediction(fitted, history, target, *limits)
                if name in RATING_MODELS
                else None
            )
            content = pickle.dumps((saved, errors))
            write_atomically(checkpoint, lambda path, content=content: path.write_bytes(content))
        reports[name], rating_errors[name] = pickle.loads(checkpoint.read_bytes())

    users = per_user_table(reports, history)
    write_atomically(folder / "users.parquet", lambda path: users.to_parquet(path, index=False))
    result = summarize(run, protocol, reports, rating_errors, users)
    if run == "rehearsal":
        result |= compare_with_reported(result["models"], protocol)
    text = json.dumps(result, indent=1) + "\n"
    write_atomically(result_path(run), lambda path: path.write_text(text))
    shutil.rmtree(checkpoints)
    show(result)


def load_window(window: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Reads only the ratings from before the end of the window: a rehearsal never loads a
    rating of the test period."""
    processed = REPO_ROOT / load_config("data")["processed_dir"]
    end = int(pd.Timestamp(window["end"]).timestamp())
    ratings = pd.read_parquet(
        processed / "marvel_ratings.parquet", filters=[("timestamp", "<", end)]
    )
    return ratings, pd.read_parquet(processed / "catalog.parquet")


def check_same_history_as_the_app(history: pd.DataFrame) -> None:
    """The served model was trained on this same history, so the test is about that model."""
    training = json.loads(MANIFEST_PATH.read_text())["training"]
    found = len(history), history["user_id"].nunique()
    if found != (training["num_ratings"], training["num_users"]):
        raise SystemExit(f"The served model was trained on other data: {training} and {found}")


def per_user_table(reports: dict, history: pd.DataFrame) -> pd.DataFrame:
    history_size = history.groupby("user_id").size()
    rows = [
        {
            "model": name,
            "scenario": scenario,
            "user_id": user_id,
            "history_size": int(history_size[user_id]),
            "ndcg@5": ndcg_at_k(shown, liked, 5),
            "ndcg@10": ndcg_at_k(shown, liked, 10),
            "shown": shown,
            "liked": sorted(liked),
        }
        for name, scenarios in reports.items()
        for scenario, report in scenarios.items()
        for user_id, (shown, liked) in report.top_lists.items()
    ]
    return pd.DataFrame(rows)


def summarize(
    run: str, protocol: dict, reports: dict, rating_errors: dict, users: pd.DataFrame
) -> dict:
    scores = {
        scenario: {name: part["ndcg@5"].to_numpy() for name, part in table.groupby("model")}
        for scenario, table in users.groupby("scenario")
    }
    candidate, statistics = protocol["candidate"], protocol["statistics"]
    models = {}
    for name, scenarios in reports.items():
        models[name] = {}
        for scenario, report in scenarios.items():
            # Two ways to the same number: the evaluator's mean and the saved lists.
            np.testing.assert_allclose(scores[scenario][name], report.full.per_user_ndcg)
            against = compare(scores[scenario][candidate], scores[scenario][name], 0.0, statistics)
            models[name][scenario] = {
                **{metric: round(value, 4) for metric, value in report.full.metrics.items()},
                "coverage@5": round(report.full.coverage[5], 4),
                "new_films_recall@5": _rounded(report.cold_in_full.metrics["recall@5"]),
                # Description, not a test: the candidate minus this model.
                "candidate_minus_model": [
                    round(v, 4) for v in (against.difference, against.low, against.high)
                ],
            }
        if error := rating_errors[name]:
            models[name]["rmse"], models[name]["mae"] = round(error.rmse, 4), round(error.mae, 4)
    example = reports[candidate]
    return {
        "run": run,
        "window": protocol["windows"][run],
        "frozen_at": json.loads(FROZEN_PATH.read_text())["frozen_at"],
        "finished_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "sizes": {
            scenario: {
                "users": report.full.num_users,
                "films": report.full.num_candidates,
                "new_films": report.cold_in_full.num_candidates,
                "liked": report.full.num_relevant,
                "users_without_history": report.num_new_users_skipped,
            }
            for scenario, report in example.items()
        },
        **judge(scores, protocol),
        "models": models,
        "by_history_size": by_history_size(users, protocol["history_groups"]),
    }


def _rounded(value: float) -> float | None:
    return None if np.isnan(value) else round(value, 4)


def by_history_size(users: pd.DataFrame, starts: list[int]) -> dict:
    labels = [f"{a}-{b - 1}" for a, b in zip(starts, starts[1:], strict=False)] + [f"{starts[-1]}+"]
    group = pd.cut(users["history_size"], [*starts, np.inf], right=False, labels=labels)
    table = users[users["scenario"] == "T0"].groupby(["model", group], observed=True)["ndcg@5"]
    result: dict[str, dict] = {}
    for (model, label), values in table:
        result.setdefault(label, {"users": len(values)})[model] = round(values.mean(), 4)
    return result


def compare_with_reported(models: dict, protocol: dict) -> dict:
    different = [
        f"{name} {scenario}: {models[name][scenario]['ndcg@5']} instead of {expected}"
        for name, both in protocol["rehearsal_expected"].items()
        for scenario, expected in zip(SCENARIOS, both, strict=True)
        if abs(models[name][scenario]["ndcg@5"] - expected) > protocol["rehearsal_tolerance"]
    ]
    return {"reproduced": not different, "different_from_reported": different}


def show(result: dict) -> None:
    print(f"\n{result['run'].upper()}, {result['window']}\n{json.dumps(result['sizes'], indent=1)}")
    for scenario in SCENARIOS:
        rows = {name: model[scenario] for name, model in result["models"].items()}
        print(f"\n{scenario}\n{pd.DataFrame(rows).T.to_string()}")
    print("\nConfirmatory comparisons")
    print(pd.DataFrame(result["comparisons"]).T.to_string())
    print(f"\nVerdict: {result['verdict']}")
    if "reproduced" in result:
        print(f"Same as the reported validation: {result['reproduced']}")
        print("\n".join(result["different_from_reported"]))


if __name__ == "__main__":
    main()
