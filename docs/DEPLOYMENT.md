# Deployment

How the app goes to Vercel. **It is not public yet:** a trial version runs behind a login.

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

## Checked on Vercel

A private trial on 2026-12-25, on the free plan, called from a home connection:

- The build takes 20 s. The function is 32 MB and runs in Frankfurt.
- 40 random sets of favorites gave the same pages as the local container, from the same model version.
- Waiting time for a recommendations page: median 93 ms, longest 115 ms of 40 requests.
- The first call to a new server took 1.2 s without the time to connect (measured once).
- Pages, images, 404s, security headers and the CDN cache of the catalog behave as described above.

Not checked yet: rate limiting, many visitors at once, and the pages in a browser on the real address.
