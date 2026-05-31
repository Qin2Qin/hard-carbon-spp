"""Minimal .env loader so credentials stay on disk, never in the repo or the chat.

No dependency on python-dotenv. Reads KEY=VALUE lines from a local .env file
(gitignored) into the environment without overwriting anything already set.
Both fetch_pdfs and extract call load_dotenv() before reading any token.
"""

from __future__ import annotations

import os
from pathlib import Path


def load_dotenv(path: str | Path = ".env") -> list[str]:
    """Load KEY=VALUE pairs from `path` into os.environ. Returns the keys loaded.

    Lines starting with # are comments. Existing environment values win, so an
    explicit `export FOO=...` in the shell overrides the file.
    """
    p = Path(path)
    if not p.exists():
        return []
    loaded = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value
            loaded.append(key)
    return loaded
