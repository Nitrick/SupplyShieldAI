from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
SOURCE_FRONTEND = REPOSITORY_ROOT / "frontend"
STATIC_FRONTEND = Path(__file__).resolve().parent / "static" / "frontend"


def patch_once(path: Path, old: str, new: str) -> None:
    source = path.read_text(encoding="utf-8")
    occurrences = source.count(old)
    if occurrences != 1:
        raise RuntimeError(
            f"Expected one deployment patch point in {path}, found "
            f"{occurrences}."
        )
    path.write_text(source.replace(old, new, 1), encoding="utf-8")


def install_dependencies(staging: Path) -> None:
    source_modules = SOURCE_FRONTEND / "node_modules"
    staged_modules = staging / "node_modules"
    if source_modules.is_dir():
        if shutil.which("node") is None:
            raise RuntimeError("Node.js is required to build the UI.")
        shutil.copytree(source_modules, staged_modules)
        return

    if not shutil.which("npm"):
        raise RuntimeError("Node.js and npm are required to build the UI.")
    if os.name == "nt":
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", "npm ci --no-audit --no-fund"],
            cwd=staging,
            check=True,
        )
    else:
        subprocess.run(
            ["npm", "ci", "--no-audit", "--no-fund"],
            cwd=staging,
            check=True,
        )


def main() -> None:
    if not (SOURCE_FRONTEND / "package-lock.json").is_file():
        raise RuntimeError("The Angular package lock file is missing.")

    with tempfile.TemporaryDirectory(
        prefix=".build-",
        dir=Path(__file__).resolve().parent,
    ) as temp:
        staging = Path(temp) / "frontend"
        shutil.copytree(
            SOURCE_FRONTEND,
            staging,
            ignore=shutil.ignore_patterns(
                "node_modules",
                "dist",
                ".angular",
                ".git",
            ),
        )

        config = staging / "src" / "app" / "app.config.ts"
        patch_once(
            config,
            "import { provideRouter } from '@angular/router';",
            "import { provideRouter, withHashLocation } from '@angular/router';",
        )
        patch_once(
            config,
            "provideRouter(routes),",
            "provideRouter(routes, withHashLocation()),",
        )

        api_config = staging / "src" / "app" / "core" / "config" / "api-config.ts"
        api_config.parent.mkdir(parents=True, exist_ok=True)
        api_config.write_text(
            """
const configuredApiBaseUrl =
  new URLSearchParams(window.location.search).get('api');

if (!configuredApiBaseUrl) {
  throw new Error(
    'The deployment API URL is missing. Open the app from its Streamlit entry point.'
  );
}

export const API_BASE_URL = configuredApiBaseUrl.replace(/\\/+$/, '');
""".lstrip(),
            encoding="utf-8",
        )

        install_dependencies(staging)
        output = staging / "deployment-output"
        node = shutil.which("node")
        if not node:
            raise RuntimeError("Node.js is required to build the UI.")
        angular_cli = (
            staging / "node_modules" / "@angular" / "cli" / "bin" / "ng.js"
        )
        subprocess.run(
            [
                node,
                str(angular_cli),
                "build",
                "--configuration",
                "production",
                "--base-href",
                "/frontend/",
                "--output-path",
                str(output),
            ],
            cwd=staging,
            check=True,
        )

        browser_output = output / "browser"
        if not (browser_output / "index.html").is_file():
            raise RuntimeError(
                f"Angular build did not produce index.html in {browser_output}."
            )

        if STATIC_FRONTEND.exists():
            shutil.rmtree(STATIC_FRONTEND)
        STATIC_FRONTEND.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(browser_output, STATIC_FRONTEND)

    print(f"Built Streamlit Angular assets at {STATIC_FRONTEND}")
    print("The original frontend source was not modified.")


if __name__ == "__main__":
    main()
