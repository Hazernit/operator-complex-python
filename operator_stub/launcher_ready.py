"""Atomic local Desktop readiness signal for Launcher contract v1."""

from __future__ import annotations

import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import UUID


def publish_ready(path: Path, launch_id: UUID) -> None:
    temporary: Path | None = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", prefix=".ready-", dir=path.parent, delete=False,
        ) as stream:
            temporary = Path(stream.name)
            json.dump({"schema_version": 1, "event": "ready", "launch_id": str(launch_id)}, stream)
        os.replace(temporary, path)
        temporary = None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
