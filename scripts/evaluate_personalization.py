"""Why do different visitors get almost the same list, and what can the app show instead?

    uv run python scripts/evaluate_personalization.py     # needs check_serving_parity.py first

An analysis, not a tuning run: no weight is changed and no model is chosen. Four parts:

compare   Personalization, diversity, coverage, novelty and exposure of the fixed hybrid, the
          bias baseline and the content model, for 1, 3 and 5 picks.
diagnose  Rankings with one ingredient changed at a time, all from the same frozen numbers.
          They are measuring tools, not candidates.
shelves   A page built from the untouched hybrid list plus shelves with fixed rules.
personas  Hand-written visitors on the production artifact.

Users: the 584 simulated visitors of scripts/evaluate_picks.py, on a model trained without them.
Every ranking uses the same candidates (the 60 films with training ratings) and the same
exclusion (the visitor's own picks). NDCG@5 also removes what the real user had rated, as in all
earlier tables. Validation only; the test set is not used.
"""

import argparse
import json
import pickle

import numpy as np
import pandas as pd
from check_serving_parity import _without_pseudo_users
from evaluate_picks import PicksData, make_picks_data
from export_model import ARTIFACTS, FITTED

from recsys.compute import ExperimentLock, run_jobs, write_atomically
from recsys.evaluation import beyond_accuracy as metrics
from recsys.export import build_artifact
from recsys.pipeline import LOCK_PATH, REPO_ROOT, load_config, title_vectors
from recsys.serving.artifact import load_artifact
from recsys.serving.scorer import HybridScorer, standardize

OUTPUT = REPO_ROOT / "reports" / "reference" / "personalization.json"
MODELS = ("hybrid", "bias", "content")


class Ranker:
    """Every ranking of the analysis for one visitor, from one frozen artifact.

    Ties. Most films share no character with one pick, so they tie at similarity 0. The content
    model breaks ties by catalog order; the same order is used here for every ranking.
    """

    def __init__(self, scorer: HybridScorer, catalog_ids: list[str]) -> None:
        self.scorer = scorer
        self.rated = scorer.artifact.num_rated
        position = {title_id: i for i, title_id in enumerate(catalog_ids)}
        self.tie_order = np.array([position[t] for t in scorer.artifact.title_ids])

    def scores(self, picks: np.ndarray, history=None) -> dict[str, np.ndarray]:
        """Name -> score of every rated title. `picks`: rows; rated ones reach the fold-in.

        `history` = (rows, stars) folds in real ratings instead of the picks.
        """
        s, a = self.scorer, self.scorer.artifact
        rows = picks[picks < self.rated]
        stars = np.full(len(rows), s.pick_rating)
        if history is not None:
            rows, stars = history
        cosine = s.similarity(np.sort(picks))
        bias = s.score_parts(None, None)["bias"]
        out = {"bias": bias, "content": cosine[: self.rated], "similarity": cosine}
        if len(rows) == 0:
            parts = s.score_parts(None, cosine)
            return out | {"hybrid": sum(parts.values()), "content_part": parts["content"]}
        vector, user_bias = s.fold_in(np.sort(rows), stars[np.argsort(rows)])
        taste = a.item_factors @ vector
        parts = s.score_parts(vector, cosine)
        level = a.mf_item_bias
        z_content = standardize(out["content"])
        return out | {
            "hybrid": sum(parts.values()),
            "content_part": parts["content"],
            "mf_part": parts["mf"],
            "taste": taste,
            "mf": level + taste,
            "mf_film_bias": level,
            "uncalibrated": s.cf_weight * standardize(level + taste)
            + (1 - s.cf_weight) * z_content,
            "no_film_bias": s.cf_weight * s._probability("mf", standardize(taste))
            + parts["content"],
            "user_bias": np.array(user_bias),
        }

    def order(self, scores: np.ndarray, excluded: np.ndarray) -> np.ndarray:
        """All candidate rows, best first, without the excluded ones."""
        ranked = np.lexsort((self.tie_order[: len(scores)], -scores))
        return ranked[~np.isin(ranked, excluded)]


# ---------------------------------------------------------------------------------- shelves
def shelves(ranker: Ranker, picks: np.ndarray, size: int) -> dict[str, list[int]]:
    """The proposed page. Rules, not weights: each shelf filters titles and keeps an existing
    order. A title appears once; the hybrid list is filled first, so it never changes.

    top_picks   the hybrid's list, exactly as validated.
    related     rated titles sharing a character with a pick, in the hybrid's order.
    new_titles  titles without ratings (series, new films), by content similarity.
    different   rated titles sharing no character with any pick, in the hybrid's order.
    """
    scores = ranker.scores(picks)
    similarity = scores["similarity"]
    rated = [int(r) for r in ranker.order(scores["hybrid"], picks)]
    unrated = [int(r) for r in ranker.order(similarity, picks) if r >= ranker.rated]
    page = {"top_picks": rated[:size]}
    left = [r for r in rated if r not in page["top_picks"]]
    page["related"] = [r for r in left if similarity[r] > 0][:size]
    page["new_titles"] = [r for r in unrated if similarity[r] > 0][:size]
    page["different"] = [r for r in left if similarity[r] <= 0][:size]
    return page


# ------------------------------------------------------------------------------------ parts
def list_metrics(lists: np.ndarray, ranker: Ranker, num_users: int, config: dict) -> dict:
    a, n = ranker.scorer.artifact, ranker.rated
    distances = metrics.jaccard_distances(lists, n)
    shown = metrics.exposure(lists, n)
    ild = metrics.intra_list_diversity(lists, a.content)
    new = metrics.novelty(lists, a.item_counts / num_users)

    def interval(statistic):
        return metrics.clustered_interval(
            statistic, len(lists), config["bootstrap_resamples"], config["seed"]
        )

    return {
        "personalization": metrics.mean_pairwise(distances),
        "personalization_95": interval(lambda w: metrics.mean_pairwise(distances, w)),
        "diversity": float(ild.mean()),
        "diversity_95": interval(lambda w: w @ ild / w.sum()),
        "novelty_bits": float(new.mean()),
        "novelty_95": interval(lambda w: w @ new / w.sum()),
        "coverage": metrics.coverage(lists, n),
        "titles_shown": len(np.unique(lists)),
        "gini": metrics.gini(shown),
        "most_common_first_title_share": float(np.bincount(lists[:, 0]).max() / len(lists)),
        "exposure": {
            a.title_ids[row]: float(shown[row]) for row in np.argsort(-shown, kind="stable")
        },
    }


def analyse() -> str:
    config = load_config("experiments/personalization")
    k = config["k"]
    data: PicksData = make_picks_data()
    fitted = pickle.loads((FITTED / "picks_without.pkl").read_bytes())
    history = _without_pseudo_users(data)
    artifact = build_artifact(
        fitted, history, data.catalog, title_vectors(data.catalog),
        load_config("evaluation")["validation_start"],
    )  # fmt: skip
    ranker = Ranker(HybridScorer(artifact), data.catalog["imdb_id"].tolist())
    movie = [t["movie_id"] for t in artifact.manifest["titles"]]
    row_of = {m: row for row, m in enumerate(movie) if m is not None}
    chosen = data.table.groupby("user_id")["movie_id"].agg(list)
    num_users = artifact.manifest["training"]["num_users"]
    full = real_histories(data, row_of)

    result = {
        "note": "Validation. 584 simulated visitors, 60 candidate films. Test set not used.",
        "k": k,
        "titles": {t["imdb_id"]: t["title"] for t in artifact.manifest["titles"]},
        "compare": {}, "diagnose": {}, "shelves": {},
    }  # fmt: skip
    for n in config["picks"]:
        picks = {
            u: np.array([row_of[m] for m in chosen[data.pseudo_ids[u, n]]]) for u in data.users
        }
        scores = {u: ranker.scores(picks[u]) for u in data.users}
        orders = {
            name: np.array([ranker.order(scores[u][name], picks[u]) for u in data.users])
            for name in (*MODELS, "mf", "taste", "mf_film_bias", "uncalibrated", "no_film_bias")
        }

        def ndcg_per_user(order):
            pairs = zip(data.users, order, strict=True)
            return np.array([data.ndcg(u, [movie[r] for r in rows]) for u, rows in pairs])

        compared = {}
        for name in MODELS:
            top = orders[name][:, :k]
            compared[name] = {"ndcg_at_5": float(ndcg_per_user(orders[name]).mean())}
            compared[name] |= list_metrics(top, ranker, num_users, config)
        zero = [
            np.mean(scores[u]["content"][o[:k]] <= 0)
            for u, o in zip(data.users, orders["content"], strict=True)
        ]
        compared["content"]["slots_with_similarity_0"] = float(np.mean(zero))
        result["compare"][f"{n} picks"] = compared
        result["diagnose"][f"{n} picks"] = diagnose(
            ranker, data, picks, scores, orders, full, ndcg_per_user, k
        )
        result["shelves"][f"{n} picks"] = measure_shelves(ranker, data, picks, movie, k)
    result["personas"] = personas(config, data.catalog)
    text = json.dumps(result, indent=1, ensure_ascii=False)
    write_atomically(OUTPUT, lambda path: path.write_text(text + "\n"))
    return f"saved {OUTPUT.relative_to(REPO_ROOT)}"


def real_histories(data: PicksData, row_of: dict) -> dict[int, tuple[np.ndarray, np.ndarray]]:
    """What the simulated visitors had really rated before the cutoff: (rows, stars)."""
    from recsys.export import load_training_history

    ratings, _ = load_training_history(load_config("evaluation")["validation_start"])
    own = ratings[ratings["user_id"].isin(data.users)].groupby("user_id")
    return {
        user: (group["movie_id"].map(row_of).to_numpy(), group["rating"].to_numpy(dtype=float))
        for user, group in own
    }


def diagnose(ranker, data, picks, scores, orders, full, ndcg_per_user, k) -> dict:
    n_titles = ranker.rated
    bias_top = orders["bias"][:, :k]
    hybrid = ndcg_per_user(orders["hybrid"])

    def summary(order: np.ndarray) -> dict:
        shared = [len(set(a) & set(b)) / k for a, b in zip(order[:, :k], bias_top, strict=True)]
        distances = metrics.jaccard_distances(order[:, :k], n_titles)
        found = ndcg_per_user(order)
        gap = found - hybrid
        return {
            "personalization": metrics.mean_pairwise(distances),
            "top_5_shared_with_bias": float(np.mean(shared)),
            "ndcg_at_5": float(found.mean()),
            "ndcg_minus_hybrid": float(gap.mean()),
            "standard_error": float(gap.std(ddof=1) / np.sqrt(len(gap))),
        }

    rankings = {name: summary(order) for name, order in orders.items()}

    # Catalog size: five random titles out of the same candidates.
    rng = np.random.default_rng(0)
    random = np.array(
        [rng.permutation(np.setdiff1d(np.arange(n_titles), picks[u])) for u in data.users]
    )
    rankings["random"] = summary(random)

    # Collaborative signal: the same model and candidates, but with the user's real history.
    known = {u: ranker.scores(picks[u], history=full[u]) for u in data.users}
    for name in ("mf", "taste"):
        order = np.array([ranker.order(known[u][name], picks[u]) for u in data.users])
        rankings[f"{name}, full history"] = summary(order)

    level = ranker.scorer.artifact.mf_item_bias

    def spread(source) -> dict:
        taste = np.array([source[u]["taste"] for u in data.users])
        stars = taste + level
        covariance = ((taste - taste.mean(1, keepdims=True)) * stars).mean(1)
        return {
            "taste_std_stars": float(taste.std(axis=1).mean()),
            "taste_share_of_mf_variance": float(np.mean(covariance / stars.var(axis=1))),
        }

    # How much of "5 stars instead of the expected rating" the fold-in explains by the user's
    # generosity, which moves every title equally, and how much by taste.
    generosity, by_taste, surprise = [], [], []
    for u in data.users:
        expected = ranker.scorer.global_mean + level[picks[u]]
        surprise.append((ranker.scorer.pick_rating - expected).mean())
        generosity.append(float(scores[u]["user_bias"]))
        by_taste.append(scores[u]["taste"][picks[u]].mean())
    content = np.array([scores[u]["content_part"] for u in data.users])
    mf_part = np.array([scores[u]["mf_part"] for u in data.users])
    total = content + mf_part
    centered = content - content.mean(1, keepdims=True)
    return {
        "rankings": rankings,
        "film_bias_std_stars": float(level.std()),
        "picks_only": spread(scores),
        "full_history": spread(known)
        | {"median_ratings": float(np.median([len(full[u][0]) for u in data.users]))},
        "fold_in_stars": {
            "surprise_per_pick": float(np.mean(surprise)),
            "explained_by_generosity": float(np.mean(generosity)),
            "explained_by_taste": float(np.mean(by_taste)),
        },
        "content_share_of_hybrid_variance": float(
            np.mean((centered * total).mean(1) / total.var(axis=1))
        ),
    }


def measure_shelves(ranker, data, picks, movie, k) -> dict:
    pages = [shelves(ranker, picks[u], k) for u in data.users]
    n_all = len(movie)
    result = {}
    for name in pages[0]:
        filled = [p[name] for p in pages if len(p[name]) == k]
        first = [p[name][0] for p in pages if p[name]]
        result[name] = {
            "mean_titles": float(np.mean([len(p[name]) for p in pages])),
            "empty_share": float(np.mean([not p[name] for p in pages])),
            "full_shelves": len(filled),
            "most_common_first_title_share": float(np.bincount(first).max() / len(first)),
            "personalization_of_full_shelves": metrics.mean_pairwise(
                metrics.jaccard_distances(np.array(filled), n_all)
            ),
        }
    # Quality of the order inside a shelf's pool: NDCG@5 of the pool ranked on its own.
    for name, keep in (("related", lambda s: s > 0), ("different", lambda s: s <= 0)):
        values = {"hybrid": [], "content": []}
        for u in data.users:
            s = ranker.scores(picks[u])
            for order_by, found in values.items():
                rows = ranker.order(s[order_by], picks[u])
                rows = rows[keep(s["content"][rows])]
                found.append(data.ndcg(u, [movie[r] for r in rows]))
        result[name]["ndcg_at_5_by_hybrid_order"] = float(np.mean(values["hybrid"]))
        result[name]["ndcg_at_5_by_content_order"] = float(np.mean(values["content"]))

    # The hero, the one title everybody sees first: the hybrid's best title, or the hybrid's best
    # title that shares a character with a pick (if none does, the hybrid's best).
    heroes = {"hybrid_first": [], "related_first": []}
    hits = {"hybrid_first": [], "related_first": []}
    for u in data.users:
        s = ranker.scores(picks[u])
        rows = ranker.order(s["hybrid"], picks[u])
        unseen = rows[[movie[r] not in data.rated[u] for r in rows]]
        for name in heroes:
            for pool, out in ((rows, heroes), (unseen, hits)):
                related = pool[s["content"][pool] > 0]
                row = related[0] if name == "related_first" and len(related) else pool[0]
                out[name].append(int(row) if out is heroes else movie[row] in data.relevant[u])
    result["hero"] = {
        name: {
            "most_common_title_share": float(np.bincount(heroes[name]).max() / len(pages)),
            "liked_later": float(np.mean(hits[name])),
        }
        for name in heroes
    }
    gap = np.array(hits["related_first"], float) - np.array(hits["hybrid_first"], float)
    result["hero"]["difference_standard_error"] = float(gap.std(ddof=1) / np.sqrt(len(gap)))

    # Whole page: every title a visitor can see, against the hybrid list alone.
    def page_distance(names) -> float:
        shown = np.zeros((len(pages), n_all))
        for row, page in enumerate(pages):
            shown[row, [r for name in names for r in page[name]]] = 1
        shared = shown @ shown.T
        size = shown.sum(1)
        union = size[:, None] + size[None, :] - shared
        distances = 1 - shared / union
        np.fill_diagonal(distances, 0)
        return metrics.mean_pairwise(distances)

    # Control: longer lists overlap differently, so compare with 20 titles of the hybrid alone.
    long = np.array([ranker.order(ranker.scores(picks[u])["hybrid"], picks[u]) for u in data.users])
    result["page"] = {
        "personalization_hybrid_20_titles": metrics.mean_pairwise(
            metrics.jaccard_distances(long[:, : 4 * k], n_all)
        ),
        "personalization_top_picks_only": page_distance(["top_picks"]),
        "personalization_whole_page": page_distance(list(pages[0])),
        "mean_titles": float(np.mean([sum(map(len, p.values())) for p in pages])),
    }
    return result


def personas(config: dict, catalog: pd.DataFrame) -> dict:
    """On the production artifact: what the app would show today, and the proposed page."""
    cutoff = load_config("evaluation")["test_start"]
    scorer = HybridScorer(load_artifact(ARTIFACTS / f"hybrid-{cutoff}"))
    ranker, k = Ranker(scorer, catalog["imdb_id"].tolist()), config["k"]
    year = catalog.set_index("imdb_id")["year"]
    titles = [f"{t['title']} ({year[t['imdb_id']]})" for t in scorer.artifact.manifest["titles"]]
    row_of = {t: row for row, t in enumerate(scorer.artifact.title_ids)}
    out = {"model_version": scorer.artifact.manifest["model_version"]}
    top = {(name, n): [] for name in MODELS for n in config["picks"]}
    for name, persona in config["personas"].items():
        rows = np.array([row_of[i] for i in persona["picks"]])
        shown = {"description": persona["description"], "picks": [titles[r] for r in rows]}
        for n in config["picks"]:
            scores = ranker.scores(rows[:n])
            for model in MODELS:
                best = ranker.order(scores[model], rows[:n])[:k]
                top[model, n].append(best)
                shown[f"{n} picks, {model}"] = [titles[r] for r in best]
            served = scorer.recommend(persona["picks"][:n], k)
            if [row_of[r.title_id] for r in served.ranked] != top["hybrid", n][-1].tolist():
                raise RuntimeError("The analysis and the server disagree")
            page = shelves(ranker, rows[:n], k)
            shown[f"{n} picks, page"] = {s: [titles[r] for r in p] for s, p in page.items()}
        out[name] = shown
    out["personalization"] = {
        f"{n} picks": {
            m: metrics.mean_pairwise(metrics.jaccard_distances(np.array(top[m, n]), ranker.rated))
            for m in MODELS
        }
        for n in config["picks"]
    }
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--timeout", type=float, default=10, help="minutes allowed")
    args = parser.parse_args()
    with ExperimentLock(LOCK_PATH):
        run_jobs({"personalization": (analyse, ())}, args.timeout)


if __name__ == "__main__":
    main()
