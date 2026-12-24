# Documentation

## Start here

| | |
|---|---|
| [FINAL_RESULTS.md](FINAL_RESULTS.md) | The held-out test: four predefined comparisons, all 12 models, negative findings, limitations. |
| [METHODOLOGY.md](METHODOLOGY.md) | Data split, scenarios, metrics, formulas of every model, selection policy. |
| [ERROR_ANALYSIS.md](ERROR_ANALYSIS.md) | Where the chosen model is right and wrong, with figures. |

## Research

| | |
|---|---|
| [MODELS.md](MODELS.md) | A short note per model: what it does and what it taught. |
| [RESULTS.md](RESULTS.md) | Every validation table, ablation and search. |
| [FINAL_EVALUATION.md](FINAL_EVALUATION.md) | The protocol, written before the test: hypotheses, statistics, stopping rules. |
| [PERSONALIZATION.md](PERSONALIZATION.md) | Why different visitors got similar lists, and the shelves that followed. |

**Rejected by rules set in advance**

| | |
|---|---|
| [Gated hybrid](RESULTS.md#gated-hybrid-rejected) | Mixing the Two-Tower into the hybrid. |
| [RATINGS.md](RATINGS.md) | Using star ratings instead of favorites. |
| [RATING_SWITCH.md](RATING_SWITCH.md) | Using them only from 10 or 20 ratings on. |

## Engineering

| | |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | Code map, modules and scripts. |
| [SERVING.md](SERVING.md) | Model file, scoring a new visitor without retraining, parity with research, speed. |
| [API.md](API.md), [DOCKER.md](DOCKER.md) | The server and its container. |
| [DEPLOYMENT.md](DEPLOYMENT.md) | The folder for the web host: what is in it, routing, checks. |
| [Frontend](../frontend/README.md) | The React app. |

## Run it yourself

| | |
|---|---|
| [SETUP.md](SETUP.md) | From a clean clone to the running app. |
| [DATA.md](DATA.md) | Sources, curated files, content features. |
| [REPRODUCE.md](REPRODUCE.md) | One command per reported result. |
