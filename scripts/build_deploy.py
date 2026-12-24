"""Build the folder that is uploaded to Vercel. Uploads nothing.

    uv run python scripts/build_deploy.py        # writes build/vercel/

The folder holds only what is copied here by name, so raw data, keys and training code cannot
reach the web by accident:

    web/     the built React app, the images that the catalog names, the README's screenshots
    server/  the API: recsys.api and recsys.serving, the model file, the title catalog

The model, the catalog and the images are not in git; docs/SETUP.md creates them.
"""

import re
import shutil
import subprocess
import sys
from pathlib import Path

from recsys.api.app import Settings, load_service

REPO_ROOT = Path(__file__).resolve().parent.parent
TARGET = REPO_ROOT / "build" / "vercel"
SCREENSHOTS = REPO_ROOT / "data" / "screenshots"  # they show film posters, so not in git
MAX_MEGABYTES = 90  # the free plan refuses an upload over 100
KINDS = {
    ".css", ".html", ".jpg", ".js", ".json", ".npz", ".png", ".py", ".svg", ".txt",
}  # fmt: skip


def model_version() -> str:
    """The one version the deployed server starts with, from deploy/main.py."""
    text = (REPO_ROOT / "deploy" / "main.py").read_text()
    return re.search(r'model_version="([^"]+)"', text)[1]


def copy_server(target: Path, settings: Settings) -> None:
    code = REPO_ROOT / "src" / "recsys"
    (target / "recsys").mkdir(parents=True)
    shutil.copy(code / "__init__.py", target / "recsys")
    for package in ("api", "serving"):
        shutil.copytree(
            code / package, target / "recsys" / package, ignore=lambda _, names: skipped(names)
        )
    shutil.copy(REPO_ROOT / "deploy" / "main.py", target)
    shutil.copy(REPO_ROOT / ".python-version", target)

    (target / "model").mkdir()
    for name in ("manifest.json", "arrays.npz"):
        shutil.copy(settings.artifact_dir / name, target / "model")
    (target / "catalog").mkdir()
    shutil.copy(settings.catalog_path, target / "catalog" / "app_catalog.json")
    shutil.copy(settings.characters_path, target / "catalog" / "characters.json")


def skipped(names: list[str]) -> list[str]:
    return [name for name in names if name == "__pycache__" or name.startswith(".")]


def write_requirements(path: Path) -> None:
    """The server's packages at the versions of uv.lock, without the training packages."""
    command = "uv export --frozen --no-default-groups --no-emit-project --no-hashes --quiet"
    exported = subprocess.run(
        command.split(), cwd=REPO_ROOT, check=True, capture_output=True, text=True
    )
    path.write_text(exported.stdout)


def copy_images(target: Path, images: set[str], images_dir: Path) -> None:
    """`images` are addresses like /artwork/posters/tt0371746.jpg."""
    for address in sorted(images):
        kind, name = address.removeprefix("/artwork/").split("/")
        folder = target / "artwork" / kind
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copy(images_dir / kind / name, folder)


def check(target: Path) -> tuple[int, float]:
    """Number of files and their size in MB. Stops at a file that should not be there."""
    files = [
        path
        for folder in ("web", "server")
        for path in (target / folder).rglob("*")
        if path.is_file()
    ]
    allowed = [p for p in files if p.suffix in KINDS and not p.name.startswith(".")]
    allowed.append(target / "server" / ".python-version")
    if strange := sorted(set(files) - set(allowed)):
        sys.exit(f"Not expected in the upload: {', '.join(str(p) for p in strange)}")
    megabytes = sum(path.stat().st_size for path in files) / 1e6
    if megabytes > MAX_MEGABYTES:
        sys.exit(f"The folder has {megabytes:.0f} MB, more than {MAX_MEGABYTES}")
    return len(files), megabytes


def main() -> None:
    settings = Settings(model_version=model_version())
    service = load_service(settings)  # stops here on a wrong or damaged model or catalog

    # Only what this script wrote: the Vercel CLI keeps the link to the project in .vercel/
    for folder in ("web", "server"):
        shutil.rmtree(TARGET / folder, ignore_errors=True)
    TARGET.mkdir(parents=True, exist_ok=True)

    build = ["npm", "run", "build", "--", "--outDir", str(TARGET / "web"), "--emptyOutDir"]
    subprocess.run(build, cwd=REPO_ROOT / "frontend", check=True)
    copy_images(TARGET / "web", service.catalog.images, settings.images_dir)
    if SCREENSHOTS.is_dir():
        shutil.copytree(SCREENSHOTS, TARGET / "web" / "screenshots", ignore=lambda _, n: skipped(n))
    copy_server(TARGET / "server", settings)
    write_requirements(TARGET / "server" / "requirements.txt")
    shutil.copy(REPO_ROOT / "deploy" / "vercel.json", TARGET)

    files, megabytes = check(TARGET)
    print(f"Model {settings.model_version}: {files} files, {megabytes:.1f} MB in {TARGET}")


if __name__ == "__main__":
    main()
