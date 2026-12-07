import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
APP_SCRIPT = REPO_ROOT / "chezmoi-mousse" / "main.py"


def _uv_env() -> dict[str, str]:
    env = os.environ.copy()
    env["UV_FROZEN"] = "1"
    return env


def main() -> int:
    use_dev = "--dev" in sys.argv
    app_args = [arg for arg in sys.argv[1:] if arg not in {"--reinstall", "--dev"}]

    if use_dev:
        cmd = [
            "uv",
            "run",
            "--project",
            str(REPO_ROOT),
            "textual",
            "run",
            "--dev",
            str(APP_SCRIPT),
            *app_args,
        ]
    else:
        cmd = [
            "uv",
            "run",
            "--project",
            str(REPO_ROOT),
            "--no-dev",
            "chezmoi-mousse",
            *app_args,
        ]

    return subprocess.run(cmd, check=False, shell=False, env=_uv_env()).returncode


if __name__ == "__main__":
    raise SystemExit(main())
