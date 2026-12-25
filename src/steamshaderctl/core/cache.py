import logging
import shutil
import stat
from pathlib import Path

from steamshaderctl.models.game import Game
from steamshaderctl.core.safety import (
    validate_cache_path,
    is_safe_to_delete,
    UnsafePathError,
    CACHE_BLOCK_MARKER,
)


logger = logging.getLogger("steamshaderctl")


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


def clear_game_cache(
    game: Game,
    dry_run: bool = True,
) -> bool:
    """Clear shadercache directory for one game."""

    safe_path: Path | None = None

    try:
        safe_path = validate_cache_path(
            game.library_path,
            game.app_id,
        )

        if not is_safe_to_delete(
            safe_path,
            game.library_path,
            game.app_id,
        ):
            logger.warning(
                "Unsafe cache path for AppID %s",
                game.app_id,
            )
            return False

        if dry_run:
            logger.info(
                "Dry-run: would clear cache for AppID %s",
                game.app_id,
            )
            return True

        if not safe_path.exists() and not safe_path.is_symlink():
            game.cache_size = 0
            game.shadercache_path = None
            return True

        safe_path = validate_cache_path(
            game.library_path,
            game.app_id,
        )

        if not is_safe_to_delete(
            safe_path,
            game.library_path,
            game.app_id,
        ):
            return False

        if safe_path.is_symlink() or not safe_path.is_dir():
            return False

        if not shutil.rmtree.avoids_symlink_attacks:
            logger.error(
                "Safe rmtree is unavailable on this platform"
            )
            return False

        shutil.rmtree(safe_path)

    except FileNotFoundError:
        if (
            safe_path is not None
            and not safe_path.exists()
            and not safe_path.is_symlink()
        ):
            game.cache_size = 0
            game.shadercache_path = None
            return True

        logger.warning(
            "Cache disappeared during deletion for AppID %s",
            game.app_id,
        )
        return False

    except (UnsafePathError, PermissionError, OSError, ValueError):
        logger.exception(
            "Failed to clear cache for AppID %s",
            game.app_id,
        )
        return False

    game.cache_size = 0
    game.shadercache_path = None

    logger.info("Cache cleared for AppID %s", game.app_id)
    return True


def block_game_cache(
    game: Game,
    dry_run: bool = False,
) -> bool:
    """Replace game shadercache directory with a marker file."""

    try:
        safe_path = validate_cache_path(
            game.library_path,
            game.app_id,
            allow_file=True,
        )

        if safe_path.is_symlink():
            return False

        if _is_our_marker(safe_path):
            if not dry_run:
                game.is_blocked = True
            return True

        if safe_path.exists():
            if not safe_path.is_dir():
                return False

            if not is_safe_to_delete(
                safe_path,
                game.library_path,
                game.app_id,
            ):
                return False

        if dry_run:
            logger.info(
                "Dry-run: would block cache for AppID %s",
                game.app_id,
            )
            return True

        if safe_path.is_dir():
            if not clear_game_cache(game, dry_run=False):
                return False

        safe_path = validate_cache_path(
            game.library_path,
            game.app_id,
            allow_file=True,
        )

        if safe_path.exists() or safe_path.is_symlink():
            return False

        with safe_path.open("xb") as marker_file:
            marker_file.write(CACHE_BLOCK_MARKER)

        game.is_blocked = True
        game.cache_size = 0
        game.shadercache_path = None

        logger.info("Cache blocked for AppID %s", game.app_id)
        return True

    except (
        UnsafePathError,
        FileExistsError,
        PermissionError,
        OSError,
        ValueError,
    ):
        logger.exception(
            "Failed to block cache for AppID %s",
            game.app_id,
        )
        return False


def unblock_game_cache(
    game: Game,
    dry_run: bool = False,
) -> bool:
    """Remove our marker file and unblock shadercache."""

    safe_path: Path | None = None

    try:
        safe_path = validate_cache_path(
            game.library_path,
            game.app_id,
            allow_file=True,
        )

        if safe_path.is_symlink():
            return False

        if not safe_path.exists():
            if not dry_run:
                game.is_blocked = False
            return True

        if safe_path.is_dir():
            if not dry_run:
                game.is_blocked = False
            return True

        if not _is_our_marker(safe_path):
            return False

        if dry_run:
            logger.info(
                "Dry-run: would unblock cache for AppID %s",
                game.app_id,
            )
            return True

        safe_path = validate_cache_path(
            game.library_path,
            game.app_id,
            allow_file=True,
        )

        if safe_path.is_symlink() or not _is_our_marker(safe_path):
            return False

        safe_path.unlink()

        game.is_blocked = False
        game.cache_size = 0
        game.shadercache_path = None

        logger.info("Cache unblocked for AppID %s", game.app_id)
        return True

    except FileNotFoundError:
        # Another process may have removed the marker.
        if (
            safe_path is not None
            and not safe_path.exists()
            and not safe_path.is_symlink()
        ):
            game.is_blocked = False
            return True

        return False

    except (
        UnsafePathError,
        PermissionError,
        OSError,
        ValueError,
    ):
        logger.exception(
            "Failed to unblock cache for AppID %s",
            game.app_id,
        )
        return False
