"""The FastAPI application.

    uv run uvicorn recsys.api.app:app              # docs at http://127.0.0.1:8000/docs

The model file and the catalog are loaded once, when the server starts, and never change after
that. A request carries everything needed to answer it (the picks), so any number of
servers can run side by side. If a file is missing or damaged the server does not start.
"""

import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from recsys.api import schemas
from recsys.api.catalog import Catalog, load_catalog
from recsys.serving.artifact import load_artifact
from recsys.serving.page import PageBuilder, PageItem, ScoringStrategy
from recsys.serving.scorer import HybridScorer, UnknownTitleError

logger = logging.getLogger("recsys.api")

REPO_ROOT = Path(__file__).resolve().parents[3]
PREFIX = "/api/v1"
DAY = 86_400
DESCRIPTION = """
Recommendations for Marvel films and series from a few picked titles. All ids are IMDb ids.

**Limits**
- *Age ratings:* the catalog has none, so nothing here is filtered for children.
- *Personalization:* with a few picks the model's own ranking is similar for everyone.
  `because_you_liked` and `explore` carry most of the difference between visitors.
- *Titles without ratings* (series, newest films) are ordered by shared characters only. The
  quality of that order could not be measured.
"""


@dataclass(frozen=True)
class Settings:
    artifact_dir: Path = REPO_ROOT / "artifacts" / "hybrid-2022-07-01"
    catalog_path: Path = REPO_ROOT / "data" / "processed" / "app_catalog.json"
    characters_path: Path = REPO_ROOT / "resources" / "marvel" / "characters.json"
    images_dir: Path = REPO_ROOT / "data" / "images"

    # Titles the app never shows, though the model knows them. Leaving them out here keeps the
    # model and its reported results as they are.
    hidden_titles: tuple[str, ...] = ("tt2245084",)  # Big Hero 6

    # The server refuses to start with any other model. None: any valid model.
    model_version: str | None = None
    # Web addresses that may call the API from a browser, when the app is on another address.
    cors_origins: tuple[str, ...] = ()

    @classmethod
    def from_environment(cls) -> "Settings":
        """RECSYS_ARTIFACT_DIR, RECSYS_CATALOG_PATH, ... override the defaults.

        An empty variable counts as not set. RECSYS_CORS_ORIGINS and
        RECSYS_HIDDEN_TITLES are separated by commas.
        """
        given = {}
        for name in cls.__dataclass_fields__:
            value = os.environ.get(f"RECSYS_{name.upper()}", "").strip()
            if not value:
                continue
            if name in ("cors_origins", "hidden_titles"):
                given[name] = tuple(o.strip().rstrip("/") for o in value.split(",") if o.strip())
            else:
                given[name] = value if name == "model_version" else Path(value)
        return cls(**given)


@dataclass(frozen=True)
class Service:
    """What a running server holds; read-only."""

    pages: PageBuilder
    catalog: Catalog
    hidden: tuple[str, ...]  # ids of the model that are not in the catalog
    manifest: dict


def load_service(settings: Settings) -> Service:
    artifact = load_artifact(settings.artifact_dir)  # checks the file against its own hashes
    version = artifact.manifest["model_version"]
    if settings.model_version not in (None, version):
        raise RuntimeError(f"Expected model {settings.model_version}, found {version}")
    hidden = tuple(t for t in artifact.title_ids if t in settings.hidden_titles)
    catalog = load_catalog(
        settings.catalog_path, settings.characters_path, artifact.title_ids, hidden
    )
    return Service(PageBuilder(HybridScorer(artifact)), catalog, hidden, artifact.manifest)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_environment()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.service = load_service(settings)
        logger.info("Serving model %s", app.state.service.manifest["model_version"])
        yield

    app = FastAPI(
        title="Marvel recommender",
        version="1.0.0",
        description=DESCRIPTION,
        lifespan=lifespan,
        responses={422: {"model": schemas.ErrorResponse, "description": "Invalid request"}},
    )
    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_methods=["GET", "POST"],
            allow_headers=["Content-Type"],
        )
    _add_error_handlers(app)
    _add_routes(app, settings)
    return app


def _add_routes(app: FastAPI, settings: Settings) -> None:
    # `exclude_unset`: a title without artwork has no `posterUrl` key at all, which is what the
    # React type `posterUrl?: string` means. Fields set to null on purpose are still sent.
    # Handlers are `async` on purpose: the work takes well under a millisecond, less than
    # handing it to a thread would.
    def service() -> Service:
        return app.state.service

    @app.get("/health", tags=["system"])
    async def health() -> schemas.HealthResponse:
        """The server is up and its model is loaded."""
        manifest = service().manifest
        return schemas.HealthResponse(
            status="ok",
            model_version=manifest["model_version"],
            training_cutoff=manifest["training"]["cutoff"],
            titles=len(service().catalog.films),
            rated_titles=manifest["training"]["num_rated_titles"],
        )

    @app.get(f"{PREFIX}/catalog", tags=["catalog"], response_model_exclude_unset=True)
    async def catalog(response: Response) -> schemas.CatalogResponse:
        """Every title, most-voted first."""
        response.headers["Cache-Control"] = "public, max-age=3600"
        return schemas.CatalogResponse(
            uses_tmdb=service().catalog.uses_tmdb, items=service().catalog.films
        )

    @app.get(f"{PREFIX}/movies/search", tags=["catalog"], response_model_exclude_unset=True)
    async def search(
        q: Annotated[str, Query(min_length=1, max_length=100, description="Part of a title")],
        kind: Annotated[Literal["film", "series"] | None, Query()] = None,
        limit: Annotated[int, Query(ge=1, le=50)] = 20,
    ) -> schemas.SearchResponse:
        """Search titles. No match gives an empty list."""
        return schemas.SearchResponse(query=q, items=service().catalog.search(q, kind, limit))

    @app.get(
        f"{PREFIX}/titles/{{title_id}}",
        tags=["catalog"],
        responses={404: {"model": schemas.ErrorResponse, "description": "No such title"}},
    )
    async def title(title_id: schemas.TitleId, response: Response) -> schemas.TitleDetails:
        """The main characters of a title and the titles related to it, for its own page.

        Related titles are the same for every visitor; they are not recommendations.
        """
        details = service().catalog.details(title_id)
        if details is None:
            raise HTTPException(404, "No such title")
        response.headers["Cache-Control"] = "public, max-age=3600"
        return schemas.TitleDetails.model_validate(details)

    @app.get(f"{PREFIX}/heroes", tags=["catalog"])
    async def heroes(response: Response) -> schemas.HeroesResponse:
        """Characters and the titles they have a lead or major role in."""
        response.headers["Cache-Control"] = "public, max-age=3600"
        return schemas.HeroesResponse(items=service().catalog.heroes)

    @app.post(
        f"{PREFIX}/recommendations/from-picks",
        tags=["recommendations"],
        response_model_exclude_unset=True,
    )
    async def recommendations(request: schemas.PicksRequest) -> schemas.RecommendationsResponse:
        """The "For you" page: a hero and up to four shelves. No title appears twice."""
        s = service()
        # To a visitor, a title that the app does not show does not exist.
        if unknown := sorted(set(request.picks + request.hidden) & set(s.hidden)):
            raise UnknownTitleError(unknown)
        page = s.pages.build(request.picks, [*request.hidden, *s.hidden], request.shelf_size)

        def show(item: PageItem) -> schemas.RecommendedTitle:
            return _recommended_title(item, s.catalog)

        return schemas.RecommendationsResponse(
            model_version=s.manifest["model_version"],
            scenario=page.scenario,
            hero=show(page.hero) if page.hero else None,
            hero_strategy=page.hero_strategy,
            sections=[
                schemas.ShelfSection(id=section.id, items=[show(i) for i in section.items])
                for section in page.sections
            ],
            hidden_sections=[
                schemas.HiddenShelf(id=h.id, reason=h.reason, available=h.available)
                for h in page.hidden_sections
            ],
            taste=schemas.Taste(tone=s.catalog.tone(list(dict.fromkeys(request.picks)))),
        )

    @app.get(
        "/artwork/{kind}/{file_name}",
        tags=["catalog"],
        response_class=FileResponse,
        responses={404: {"model": schemas.ErrorResponse, "description": "No such image"}},
    )
    async def artwork(
        kind: Literal["posters", "backdrops", "portraits"], file_name: str
    ) -> FileResponse:
        """The images behind `posterUrl`, `backdropUrl` and `portraitUrl`."""
        path = settings.images_dir / kind / file_name
        # Only addresses that the catalog gives reach the disk, so a path cannot leave the folder.
        # With the catalog without TMDB, images that happen to be there are not served either.
        known = f"/artwork/{kind}/{file_name}" in service().catalog.images
        if not (known and path.is_file()):
            raise HTTPException(404, "No such image")
        headers = {"Cache-Control": f"public, max-age={DAY}"}
        return FileResponse(path, media_type="image/jpeg", headers=headers)


def _recommended_title(item: PageItem, catalog: Catalog) -> schemas.RecommendedTitle:
    why = item.explanation
    by_content = why.strategy is ScoringStrategy.CONTENT_SIMILARITY
    return schemas.RecommendedTitle(
        film=catalog.by_id[item.title_id],
        position=item.position,
        hybrid_rank=item.hybrid_rank,
        score=schemas.Score(
            value=item.score,
            type="cosine_similarity" if by_content else "liked_probability",
            parts=item.parts,
        ),
        explanation=schemas.Explanation(
            reason_type=why.reason,
            scoring_strategy=why.strategy,
            source_ids=why.source_ids,
            shared_characters=[
                schemas.SharedCharacter(id=c.id, name=c.name, source_ids=c.source_ids)
                for c in why.shared_characters
            ],
        ),
    )


# ---------------------------------------------------------------------------------- errors
def _add_error_handlers(app: FastAPI) -> None:
    """Every error has the same body: {"error": {"code", "message", "details"}}."""

    @app.exception_handler(RequestValidationError)
    async def invalid(_: Request, error: RequestValidationError) -> JSONResponse:
        details = [
            schemas.ErrorDetail(
                field=".".join(str(part) for part in e["loc"][1:]) or None, message=e["msg"]
            )
            for e in error.errors()
        ]
        return _error(422, "validation_error", "The request is not valid", details)

    @app.exception_handler(UnknownTitleError)
    async def unknown_title(_: Request, error: UnknownTitleError) -> JSONResponse:
        details = [schemas.ErrorDetail(message=title_id) for title_id in error.title_ids]
        return _error(422, "unknown_title", "Some titles are not in the catalog", details)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, error: StarletteHTTPException) -> JSONResponse:
        code = {404: "not_found", 405: "method_not_allowed"}.get(error.status_code, "http_error")
        return _error(error.status_code, code, str(error.detail), headers=error.headers)

    @app.exception_handler(Exception)
    async def unexpected(_: Request, error: Exception) -> JSONResponse:
        # The server logs the traceback; the visitor gets no internals.
        return _error(500, "internal_error", "Something went wrong")


def _error(
    status: int, code: str, message: str, details: list | None = None, headers: dict | None = None
) -> JSONResponse:
    body = schemas.ErrorResponse(
        error=schemas.ErrorBody(code=code, message=message, details=details or [])
    )
    return JSONResponse(body.model_dump(by_alias=True), status, headers=headers)


app = create_app()
