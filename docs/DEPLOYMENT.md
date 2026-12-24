# Deployment

How the app goes to Vercel. **It is not online yet;** the parts that need the real host are listed at the end.

```bash
uv run python scripts/build_deploy.py      # writes build/vercel/, uploads nothing
```

The model, the title catalog and the images are not in git, so a push to GitHub cannot deploy the app. The
script builds one folder on a computer that has them ([SETUP.md](SETUP.md)):

| Folder | Content | Served by |
|---|---|---|
| `web/` | The built React app and the 825 images that the catalog names | The CDN |
| `server/` | `recsys.api`, `recsys.serving`, the model file, the title catalog, `requirements.txt` | A Python function |

849 files, 50 MB. Everything is copied by name: raw ratings, keys and training code are not in the folder, and
the script stops if it finds an unexpected file type, more than 90 MB, or another model than the one in
[`deploy/main.py`](../deploy/main.py). `requirements.txt` has the versions of `uv.lock` without the training packages.

## Routing and headers

[`deploy/vercel.json`](../deploy/vercel.json) puts both parts on one address, so the browser needs no CORS:

- `/api/...` goes to the server.
- A page such as `/title/tt4154796` gets `index.html`. A missing image or script stays a 404.
- `/health` and `/docs` of the API are not public.
- A content security policy allows scripts, images and requests only from the site itself, and fonts from Google Fonts.
- The CDN keeps the catalog and title details for a day, so that most visits do not wait for Python to start.

## Checked on a computer

With a small local stand-in for these routing rules, on 2026-12-25:

- 500 random sets of favorites gave the same titles in the same order as the Docker container. Scores differ by at
  most 4e-15.
- Choosing favorites, the recommendations, a title page and search work, with no blocked request or broken image.
- A first visit with the favorites picker loads 10.8 MB in 101 requests.

## Not checked yet

Vercel's own build and routing, the start time of the function, the CDN cache of the API, and rate limiting. They
need a private preview deployment first.
