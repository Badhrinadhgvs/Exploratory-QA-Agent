"""Artifact port and local, checksum-backed implementation."""

import hashlib
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4


@dataclass(frozen=True)
class StoredArtifact:
    uri: str
    sha256: str
    byte_size: int


class LocalArtifactStore:
    """Stores bytes below a single configured root; callers cannot select paths."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def put(self, run_id: str, kind: str, content: bytes, suffix: str = ".bin") -> StoredArtifact:
        if not run_id or not kind.replace("_", "").isalnum() or not suffix.startswith("."):
            raise ValueError("invalid artifact metadata")
        digest = hashlib.sha256(content).hexdigest()
        relative = Path(run_id) / kind / f"{uuid4()}{suffix}"
        destination = (self.root / relative).resolve()
        if self.root not in destination.parents:
            raise ValueError("artifact path escapes root")
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_suffix(destination.suffix + ".tmp")
        temporary.write_bytes(content)
        temporary.replace(destination)
        return StoredArtifact(uri=relative.as_posix(), sha256=digest, byte_size=len(content))

    def read(self, uri: str) -> bytes:
        candidate = (self.root / uri).resolve()
        if self.root not in candidate.parents or not candidate.is_file():
            raise FileNotFoundError("artifact does not exist")
        return candidate.read_bytes()
