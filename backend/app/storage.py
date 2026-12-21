from __future__ import annotations

import hashlib
from pathlib import Path

import httpx


class SecureFileStorage:
    def __init__(self, root: str) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def store_url(self, claim_id: str, source_url: str) -> tuple[Path, str, int]:
        claim_dir = self.root / claim_id
        claim_dir.mkdir(parents=True, exist_ok=True)

        if source_url.startswith("file://"):
            content = Path(source_url.removeprefix("file://")).read_bytes()
            filename = Path(source_url.removeprefix("file://")).name
        elif "://" not in source_url:
            content = Path(source_url).read_bytes()
            filename = Path(source_url).name
        else:
            with httpx.Client(follow_redirects=True, timeout=30) as client:
                response = client.get(source_url)
                response.raise_for_status()
                content = response.content
                filename = source_url.rstrip("/").split("/")[-1].split("?")[0] or "document.bin"

        digest = hashlib.sha256(content).hexdigest()
        dest = claim_dir / f"{digest[:16]}_{filename}"
        if not dest.exists():
            dest.write_bytes(content)
        return dest, digest, len(content)
