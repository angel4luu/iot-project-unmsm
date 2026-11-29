"""File and runtime provenance shared by simulation evidence commands."""

import hashlib
import platform
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def file_record(path: Path) -> dict[str, str]:
    path = path.resolve()
    with path.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    return {
        "path": str(path.relative_to(REPO) if path.is_relative_to(REPO) else path),
        "sha256": digest,
    }


def command_output(*args: str) -> str:
    return subprocess.check_output(args, cwd=REPO, text=True).strip()  # noqa: S603


def provenance() -> dict:
    return {
        "code_commit": command_output("git", "rev-parse", "HEAD"),
        "git_dirty": bool(command_output("git", "status", "--porcelain")),
        "environment": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "uv": command_output("uv", "--version"),
            "docker_server": command_output("docker", "version", "--format", "{{.Server.Version}}"),
            "docker_compose": command_output("docker", "compose", "version", "--short"),
            "services_ingestion_uv_lock": file_record(REPO / "services/ingestion/uv.lock"),
            "stack_images": command_output(
                "docker",
                "compose",
                "-f",
                "infrastructure/compose.yaml",
                "--env-file",
                ".env",
                "images",
                "--quiet",
            ).splitlines(),
        },
    }
