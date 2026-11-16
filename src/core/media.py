"""``MediaAsset``: one media file and everything that travels with it.
"""

import uuid
from dataclasses import dataclass, field
from pathlib import Path

from src.core.config import (
    DEFAULT_RETRY_ATTEMPTS, DEFAULT_RETRY_DELAY_SECONDS,
)
from src.core.fileops import (
    safe_delete, safe_move, safe_rename,
)

@dataclass
class MediaAsset:
    primary_path: Path
    sidecars: dict[str, Path] = field(default_factory=dict)
    metadata: dict = field(default_factory=dict)
    asset_id: str = field(default_factory=lambda: uuid.uuid4().hex)

    def __post_init__(self):
        self.primary_path = Path(self.primary_path)
        self.sidecars = {
            name: Path(path)
            for name, path in self.sidecars.items()
        }

    @property
    def all_paths(self) -> list[Path]:
        return [self.primary_path] + list(self.sidecars.values())

    def existing_paths(self) -> list[Path]:
        return [
            path
            for path in self.all_paths
            if path.exists()
        ]

    def register_sidecar(self, name: str, path: str | Path) -> None:
        self.sidecars[name] = Path(path)

    def rename_all(self, new_stem: str, attempts=DEFAULT_RETRY_ATTEMPTS,
                   delay_seconds=DEFAULT_RETRY_DELAY_SECONDS) -> "MediaAsset":
        original_primary = self.primary_path
        original_sidecars = dict(self.sidecars)
        moved: list[tuple[Path, Path]] = []

        try:
            new_primary = self.primary_path.with_name(new_stem + self.primary_path.suffix)
            if self.primary_path.exists() and new_primary != self.primary_path:
                safe_rename(self.primary_path, new_primary, attempts, delay_seconds)
                moved.append((new_primary, self.primary_path))
            self.primary_path = new_primary

            for name, sidecar_path in list(self.sidecars.items()):
                new_sidecar = sidecar_path.with_name(new_stem + sidecar_path.suffix)
                if sidecar_path.exists() and new_sidecar != sidecar_path:
                    safe_rename(sidecar_path, new_sidecar, attempts, delay_seconds)
                    moved.append((new_sidecar, sidecar_path))
                self.sidecars[name] = new_sidecar
        except Exception:
            for current, previous in reversed(moved):
                if current.exists() and not previous.exists():
                    safe_rename(current, previous, attempts, delay_seconds)
            self.primary_path = original_primary
            self.sidecars = original_sidecars
            raise

        return self

    def move_all(self, destination_dir: str | Path, attempts=DEFAULT_RETRY_ATTEMPTS,
                 delay_seconds=DEFAULT_RETRY_DELAY_SECONDS) -> "MediaAsset":
        destination_dir = Path(destination_dir)
        original_primary = self.primary_path
        original_sidecars = dict(self.sidecars)
        moved: list[tuple[Path, Path]] = []

        try:
            new_primary = destination_dir / self.primary_path.name
            if self.primary_path.exists() and new_primary != self.primary_path:
                safe_move(self.primary_path, new_primary, attempts, delay_seconds)
                moved.append((new_primary, self.primary_path))
            self.primary_path = new_primary

            for name, sidecar_path in list(self.sidecars.items()):
                new_sidecar = destination_dir / sidecar_path.name
                if sidecar_path.exists() and new_sidecar != sidecar_path:
                    safe_move(sidecar_path, new_sidecar, attempts, delay_seconds)
                    moved.append((new_sidecar, sidecar_path))
                self.sidecars[name] = new_sidecar
        except Exception:
            for current, previous in reversed(moved):
                if current.exists() and not previous.exists():
                    safe_move(current, previous, attempts, delay_seconds)
            self.primary_path = original_primary
            self.sidecars = original_sidecars
            raise

        return self

    def delete_all(self, attempts=DEFAULT_RETRY_ATTEMPTS,
                   delay_seconds=DEFAULT_RETRY_DELAY_SECONDS) -> None:
        for path in self.existing_paths():
            safe_delete(path, attempts, delay_seconds)
