# The container

One image with the API of [API.md](API.md): the server, the model file and the title catalog. No
PyTorch, training code, ratings or artwork.

```bash
docker compose up --build        # http://127.0.0.1:8000/docs
```

The model file and the catalog are not in git, so they must exist first: [SETUP.md](SETUP.md) creates
them from a clean clone. Without them the build stops.

## Measured

`scripts/benchmark_container.py` on an Apple Silicon Mac, ARM64 image, limited to one processor and
512 MB. The client is on the same computer, so there is no network time.

| | |
|---|---|
| Image, to download / unpacked | 75 MB / 269 MB |
| Start to first answer, median / slowest of 10 | 0.57 s / 0.64 s |
| Memory after loading / highest | 44 MB / 59 MB |
| Clean stop | 0.5 s |

| Request (5,000 each) | Clients | Container P50 / P95 (ms) | Without Docker P50 / P95 (ms) |
|---|---|---|---|
| Recommendations, 3 picks | 1 | 1.22 / 1.39 | 0.67 / 0.75 |
| Recommendations, 3 picks | 8 | 4.71 / 9.49 | 3.88 / 7.79 |
| Search | 1 | 0.62 / 0.80 | 0.19 / 0.21 |
| Health | 1 | 0.44 / 0.62 | 0.10 / 0.11 |

- The difference from running without Docker is about half a millisecond with one client, even on
  `/health`. That points to Docker Desktop's network layer on a Mac, not to the model.
- Start time is with the image already on the computer. In the cloud, the first start also has to
  bring the image and allocate a machine.
- Memory is what the system counts for the container, so it is not the same measure as the process
  memory in API.md.

**Checked on both ARM64 and AMD64:** all 1,752 pages of the simulated visitors have the same titles and
ranks as the inference module outside the container (scores differ by less than 1e-14, from rounding on
another math library). AMD64 ran in emulation on this Mac, so its speed was not measured.

## What is inside

- **Packages:** 17 packages at locked versions, from five direct dependencies (NumPy, FastAPI, uvicorn, uvloop,
  httptools). Training packages moved to the `training` group in `pyproject.toml`. `uv sync` on a
  development computer still installs everything.
- **Files:** `.dockerignore` blocks everything and lets in a short list. A new private file stays out
  unless someone adds it.
- **User:** number 10001, not root. The application files belong to root, so the server cannot change
  them. Compose also makes the disk read-only and removes all system privileges.
- **Base:** `python:3.12-slim-bookworm`, fixed by digest. Security updates of the base need a new digest.
  Alpine would be smaller, but this base uses the same standard Linux wheels as most servers.

## The same model every time

1. The Dockerfile names the model version (`MODEL_VERSION`).
2. The loader compares the numbers and settings with the hashes in the manifest.
3. The build loads the model once and stops if it is damaged or has another version.
4. The server does the same check at every start.

To ship a new model:

```bash
docker build --build-arg MODEL_VERSION=<version> --build-arg MODEL_DIR=artifacts/<folder> -t marvel-recsys-api .
```

## Settings

| Variable | In the image | Meaning |
|---|---|---|
| `PORT` | 8000 | Cloud Run sets it |
| `HOST` | 0.0.0.0 | Address to listen on |
| `LOG_LEVEL` | info | |
| `RECSYS_CORS_ORIGINS` | empty | Web addresses that may call the API from a browser, separated by commas |
| `RECSYS_HIDDEN_TITLES` | `tt2245084` | Titles of the model that the app never shows, separated by commas |
| `RECSYS_MODEL_VERSION` | the build's version | Any other model stops the start |
| `RECSYS_ARTIFACT_DIR`, `RECSYS_CATALOG_PATH`, `RECSYS_CHARACTERS_PATH`, `RECSYS_IMAGES_DIR` | under `/app` | File locations |

There are no secrets in the image, and the server needs none.

## Health

Docker calls `/health` every 30 seconds with a small Python script (the image has no curl). The server
only answers after the model is loaded. Cloud Run ignores Docker's health check: set its startup and
liveness probes to `GET /health`.

## Both architectures

```bash
docker buildx build --platform linux/amd64,linux/arm64 -t marvel-recsys-api:multi .
```

Cloud Run needs `linux/amd64`. An image built on an Apple Silicon Mac without `--platform` is ARM64 only
and will not start there.

## Before deploying (nothing is deployed yet)

- **Artwork.** The images are not in the container because they are copyrighted. Compose lends
  `data/images` to it. On Cloud Run `/artwork` returns 404 and the app shows its color cards, until
  there is a source that the licenses allow. `--build-arg CATALOG=app_catalog_no_tmdb.json` builds the
  image without any TMDB content ([SETUP.md](SETUP.md#without-tmdb)).
- **Vercel and Cloud Run are two addresses.** Either Vercel forwards `/api` and `/artwork` to Cloud Run
  (one address for the browser, no CORS), or the app calls Cloud Run directly and its address goes in
  `RECSYS_CORS_ORIGINS`. Forwarding is simpler, because `posterUrl` is a path without an address.
- **Keep the image registry private.** The image has overviews from TMDB and a model trained on
  MovieLens; both have terms of use. TMDB's terms also exclude applications based on machine learning,
  so a public release needs their written permission or a catalog without TMDB content
  ([SETUP.md](SETUP.md#licenses)).
- **The API is open.** It has no login and no rate limit. Set a maximum number of instances.

## Reproduce

```bash
docker compose build
uv run python scripts/benchmark_container.py
docker build --platform linux/amd64 -t marvel-recsys-api:amd64 .
uv run python scripts/benchmark_container.py --image marvel-recsys-api:amd64 --check-only
```
