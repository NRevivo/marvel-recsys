# Reproducing the results

First build the data: [SETUP.md](SETUP.md), or only the ratings and catalog: [DATA.md](DATA.md#download-and-build).
Each command reads its settings and seeds from `configs/` and writes to `data/reports/`. None of them scores
the test set: that was done once ([final results](FINAL_RESULTS.md)).

`--freeze` replaces `configs/final/frozen.json`. Use it only in your own copy, for data you built again; the committed
file belongs to the reported result.

| Result | Command | Settings | Runs |
|---|---|---|---|
| MF search (SGD and ALS, 3 seeds) | `uv run python scripts/run_experiments.py mf_search` | `configs/experiments/mf_search.yaml` | 24 fits |
| PyTorch MSE and BPR | `uv run python scripts/run_experiments.py torch_mf` | `configs/experiments/torch_mf.yaml` | 11 fits |
| SGD learning rate (training loss only) | `uv run python scripts/run_experiments.py mf_learning_rate` | `configs/experiments/mf_learning_rate.yaml` | 3 fits |
| Hybrid calibration and weights | `uv run python scripts/tune_hybrid.py` | `configs/experiments/hybrid_tuning.yaml` | 12 monthly fits |
| T0 and T1 tables | `uv run python scripts/evaluate.py` | `configs/evaluation.yaml` | every model once |
| Hybrid ablation on T0 and T1 | `uv run python scripts/evaluate.py --ablation` | `configs/hybrid.yaml` | 1 fit |
| Rolling table, ablation, calibration | `uv run python scripts/evaluate_rolling.py` | `configs/rolling.yaml` | 12 monthly fits per model |
| Two-Tower steps, tuning window (after the hybrid row) | `uv run python scripts/tune_two_tower.py` | `configs/experiments/two_tower_tuning.yaml` | 10 variants, 12 monthly fits each |
| Two-Tower steps, validation | `uv run python scripts/run_experiments.py two_tower` | `configs/experiments/two_tower.yaml` | 15 fits |
| Gated hybrid (after the hybrid row) | `uv run python scripts/evaluate_gate.py`, then `plot_gate.py` | `configs/experiments/gated_hybrid.yaml` | 25 fits of the Two-Tower, 13 of the hybrid |
| Star ratings | `uv run python scripts/evaluate_ratings.py`, then `plot_ratings.py` | `configs/experiments/explicit_ratings.yaml` | 5 ALS fits, about 9 minutes |
| Rating switch | `uv run python scripts/evaluate_switch.py`, then `plot_switch.py` | `configs/experiments/rating_switch.yaml` | 5 ALS fits, about 3 minutes |
| Users with 1, 3 or 5 picks | `uv run python scripts/evaluate_picks.py` | in the script | 7 models once |
| Model file for serving | `uv run python scripts/export_model.py` (parity also needs `--cutoff 2021-07-01`) | `configs/hybrid.yaml`, `configs/mf.yaml` | 1 fit each |
| Personalization analysis (after serving parity) | `uv run python scripts/evaluate_personalization.py`, then `plot_personalization.py` | `configs/experiments/personalization.yaml` | none |
| Error analysis (after `final_evaluation.py --rehearsal`) | `uv run python scripts/analyze_errors.py`, then `plot_errors.py` | none | none |
| Final evaluation, rehearsed on validation | `uv run python scripts/final_evaluation.py --freeze`, then `--rehearsal` | `configs/final/protocol.yaml` | every model once, 10 minutes |
| Final tables and figures (from saved results) | `uv run python scripts/summarize_final.py` | none | none |
| API speed and page checks (needs the model file) | `uv run python scripts/benchmark_api.py` | in the script | none |
| Container checks, size and speed | `docker compose build`, then `uv run python scripts/benchmark_container.py` | `Dockerfile` | none |
| Serving parity, speed and size | `uv run python scripts/check_serving_parity.py`, then `benchmark_serving.py` | in the scripts | 2 fits |

`run_experiments.py` saves every run's training history, draws the training curves and prints
the difference from the reported numbers (`reports/reference/`). `--only k32_l0.1` runs a
subset, `--check` only compares.

Heavy scripts run one job at a time on at most 2 cores, at low priority, with a time limit per
job, and refuse to start while another one is running (`src/recsys/compute.py`). Finished jobs
are saved, so rerunning the same command continues where it stopped (`evaluate.py` needs
`--resume` for that). Curves of the reported search: `reports/figures/mf_training_curves.png`.
