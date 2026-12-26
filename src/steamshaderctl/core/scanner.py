import os
import stat
from pathlib import Path
from collections.abc import Iterable

from steamshaderctl.models.game import Game
from steamshaderctl.core.safety import (
    validate_app_id,
    CACHE_BLOCK_MARKER,
    UnsafePathError,
)


def _is_our_marker(path: Path) -> bool:
    """Check whether a regular file contains our exact marker."""
    try:
        file_stat = path.stat(follow_symlinks=False)
        if not stat.S_ISREG(file_stat.st_mode):
            return False
        if file_stat.st_size != len(CACHE_BLOCK_MARKER):
            return False
        with path.open("rb") as marker_file:
            return marker_file.read(len(CACHE_BLOCK_MARKER) + 1) == (
                CACHE_BLOCK_MARKER
            )
    except OSError:
        return False


def get_cache_size(cache_path: Path) -> int:
    """Calculate total size of regular files in a directory."""
    if cache_path.is_symlink() or not cache_path.is_dir():
        return 0
    total_size = 0
    directories = [cache_path]
    while directories:
        current_dir = directories.pop()
        try:
            with os.scandir(current_dir) as entries:
                for entry in entries:
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            directories.append(Path(entry.path))
                        elif entry.is_file(follow_symlinks=False):
                            total_size += entry.stat(
                                follow_symlinks=False
                            ).st_size
                    except OSError:
                        continue
        except OSError:
            continue
    return total_size


def scan_game_cache(game: Game) -> Game:
    """Find and calculate shadercache for one game."""
    game.shadercache_path = None
    game.cache_size = 0
    game.is_blocked = False
    game.is_frozen = False

    try:
        app_id = validate_app_id(game.app_id)
        library_path = game.library_path.resolve(strict=True)
        steamapps = library_path / "steamapps"
        if steamapps.is_symlink() or not steamapps.is_dir():
            return game
        steamapps = steamapps.resolve(strict=True)
        if not steamapps.is_relative_to(library_path):
            return game

        shadercache_root = steamapps / "shadercache"
        if shadercache_root.is_symlink() or not shadercache_root.is_dir():
            return game
        shadercache_root = shadercache_root.resolve(strict=True)
        if not shadercache_root.is_relative_to(steamapps):
            return game

        cache_path = shadercache_root / app_id
        if cache_path.is_symlink():
            return game

        if cache_path.exists():
            cache_stat = cache_path.stat(follow_symlinks=False)
            if stat.S_ISREG(cache_stat.st_mode):
                game.is_blocked = _is_our_marker(cache_path)
                return game
            if not stat.S_ISDIR(cache_stat.st_mode):
                return game
            game.shadercache_path = cache_path
            game.cache_size = get_cache_size(cache_path)
            try:
                if not os.access(cache_path, os.W_OK):
                    game.is_frozen = True
            except OSError:
                pass
            return game
        return game
    except (OSError, ValueError, UnsafePathError):
        return game


def scan_games_cache(games: Iterable[Game]) -> list[Game]:
    """Scan shadercache directories for all installed games."""
    return [scan_game_cache(game) for game in games]