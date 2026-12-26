from dataclasses import dataclass
from pathlib import Path


@dataclass
class Game:
    app_id: str
    name: str
    install_dir: Path
    library_path: Path
    shadercache_path: Path | None = None
    cache_size: int = 0
    is_blocked: bool = False
    is_frozen: bool = False
