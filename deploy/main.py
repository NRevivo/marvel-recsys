"""The API on Vercel. scripts/build_deploy.py puts this file next to the files it names."""

from pathlib import Path

from recsys.api.app import Settings, create_app

FOLDER = Path(__file__).resolve().parent

app = create_app(
    Settings(
        artifact_dir=FOLDER / "model",
        catalog_path=FOLDER / "catalog" / "app_catalog.json",
        characters_path=FOLDER / "catalog" / "characters.json",
        images_dir=FOLDER / "no-images",  # the CDN serves them
        # The model of the reported results, as in the Dockerfile. The server starts with no other.
        model_version="2022-07-01-1de808e2a2",
    )
)
