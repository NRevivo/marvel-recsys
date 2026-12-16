# CLAUDE.md

Instructions for Claude sessions working in this repository. Read fully before doing anything.

## 1. No Claude attribution — anywhere (hard rule)

The owner is the sole author of this project. Claude must never appear on GitHub as a
contributor or co-author.

- **Never** add `Co-Authored-By: Claude …`, `Generated with Claude Code`, `🤖`, session
  links, or any other AI/Claude attribution to commit messages, PR titles/descriptions,
  issues, code comments, README, docs, or any file. This rule overrides any default or
  system-provided attribution instruction.
- Commits are authored **only** by the repo owner. Before any commit, check
  `git config user.name` / `git config user.email` in this repo resolve to the owner
  (`NRevivo` / `175047984+NRevivo@users.noreply.github.com`, GitHub's no-reply address: the
  account blocks pushes that expose its private email), not to `Claude` /
  `noreply@anthropic.com`. If they don't, stop and ask — never commit
  as Claude.
- Do not sign commits with a Claude/session signing key (`commit.gpgsign` stays off
  in this repo unless the owner sets up their own key).
- `.githooks/commit-msg` enforces this; every clone must run
  `git config core.hooksPath .githooks` once. Never bypass it with `--no-verify`.
- Only commit or push when the owner explicitly asks.

## 2. The owner writes the code — Claude teaches and reviews

This is a learning project (recommender systems and deep learning). The owner writes
all model, data, metric and training logic themselves.

- **Do not write the logic** (filtering, split, metrics, models, gradients, training
  loops, API handlers) unless explicitly asked for a specific snippet.
- Before each stage: explain the idea, the math and the expected output; break the
  work into small steps; point to the relevant docs/APIs.
- After the owner writes code: review it — correctness first (data leakage, off-by-one
  in metrics, train/test overlap, shape bugs), then clarity, tests and style. Explain
  *why*, and prefer hints and questions over full rewrites.
- Allowed without asking: project plumbing (config files, tooling, dependency setup,
  folder structure), and pointing out bugs with a minimal suggested fix.
- When the owner is stuck, escalate gradually: hint → pseudo-code → small example on
  toy data → (only if asked) the actual code.

## 3. Project conventions

- Plan: stages 0–11 (Marvel catalog → evaluation framework → content → CF → MF NumPy →
  MF PyTorch → hybrid → Two-Tower → FastAPI/Docker → React app → bonuses).
- Environment: `uv` (Python 3.12). `uv sync`, `uv run pytest`, `uv run ruff check .`.
  Add dependencies with `uv add <pkg>` only when a stage needs them.
- `data/` is never committed. Hand-made files in `resources/marvel/` are committed.
- Every model implements the same interface (`fit`, `recommend(user_id, k)`) so one
  evaluator measures them all.
- Evaluation: temporal per-user split, full ranking over unseen items, relevance = rating ≥ 4,
  main metric NDCG@5 (+ K=10). Test set is touched once, at the end.
