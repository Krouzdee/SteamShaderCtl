import logging
import os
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


def freeze_game_cache(game: Game, dry_run: bool = False) -> bool:
    """Recursively remove write permissions from the shadercache directory.

    Files become 0o444, directories become 0o555. The traversal runs
    bottom-up so that we can still descend into directories after their
    contents have been locked.
    """
    safe_path: Path | None = None
    try:
        safe_path = validate_cache_path(game.library_path, game.app_id)
        if safe_path.is_symlink():
            return False
        if not safe_path.exists():
            return False
        if not safe_path.is_dir():
            return False
        if not is_safe_to_delete(safe_path, game.library_path, game.app_id):
            logger.warning(
                "Unsafe cache path for AppID %s", game.app_id
            )
            return False

        if dry_run:
            logger.info(
                "Dry-run: would freeze cache for AppID %s", game.app_id
            )
            return True

        for dirpath, _dirnames, filenames in os.walk(
            safe_path, topdown=False
        ):
            dir_path = Path(dirpath)
            for filename in filenames:
                file_path = dir_path / filename
                if file_path.is_symlink():
                    continue
                try:
                    file_path.chmod(0o444)
                except OSError as error:
                    logger.warning(
                        "Cannot chmod file %s: %s", file_path, error
                    )
                    return False
            try:
                dir_path.chmod(0o555)
            except OSError as error:
                logger.warning(
                    "Cannot chmod directory %s: %s", dir_path, error
                )
                return False

        game.is_frozen = True
        logger.info("Cache frozen for AppID %s", game.app_id)
        return True
    except (UnsafePathError, PermissionError, OSError, ValueError):
        logger.exception("Failed to freeze cache for AppID %s", game.app_id)
        return False


def unfreeze_game_cache(game: Game, dry_run: bool = False) -> bool:
    """Restore write permissions on a previously frozen shadercache.

    Files become 0o644, directories become 0o755. Traversal runs top-down
    so that we unlock the root directory first and can descend afterwards.
    """
    safe_path: Path | None = None
    try:
        safe_path = validate_cache_path(
            game.library_path, game.app_id, allow_file=True
        )
        if safe_path.is_symlink():
            return False

        if not safe_path.exists():
            if not dry_run:
                game.is_frozen = False
            return True

        if not safe_path.is_dir():
            return False

        if dry_run:
            logger.info(
                "Dry-run: would unfreeze cache for AppID %s", game.app_id
            )
            return True

        try:
            safe_path.chmod(0o755)
        except OSError as error:
            logger.warning(
                "Cannot chmod root directory %s: %s", safe_path, error
            )
            return False

        for dirpath, _dirnames, filenames in os.walk(
            safe_path, topdown=True
        ):
            dir_path = Path(dirpath)
            try:
                dir_path.chmod(0o755)
            except OSError as error:
                logger.warning(
                    "Cannot chmod directory %s: %s", dir_path, error
                )
                return False
            for filename in filenames:
                file_path = dir_path / filename
                if file_path.is_symlink():
                    continue
                try:
                    file_path.chmod(0o644)
                except OSError as error:
                    logger.warning(
                        "Cannot chmod file %s: %s", file_path, error
                    )
                    return False

        game.is_frozen = False
        logger.info("Cache unfrozen for AppID %s", game.app_id)
        return True
    except (UnsafePathError, PermissionError, OSError, ValueError):
        logger.exception(
            "Failed to unfreeze cache for AppID %s", game.app_id
        )
        return False



def clear_game_cache(game: Game, dry_run: bool = True) -> bool:
    """Clear shadercache directory for one game."""
    safe_path: Path | None = None
    try:
        safe_path = validate_cache_path(game.library_path, game.app_id)
        if not is_safe_to_delete(
            safe_path, game.library_path, game.app_id
        ):
            logger.warning(
                "Unsafe cache path for AppID %s", game.app_id
            )
            return False

        if dry_run:
            logger.info(
                "Dry-run: would clear cache for AppID %s", game.app_id
            )
            return True

        if not safe_path.exists() and not safe_path.is_symlink():
            game.cache_size = 0
            game.shadercache_path = None
            game.is_frozen = False
            return True

        safe_path = validate_cache_path(game.library_path, game.app_id)
        if not is_safe_to_delete(
            safe_path, game.library_path, game.app_id
        ):
            return False
        if safe_path.is_symlink() or not safe_path.is_dir():
            return False

        if not shutil.rmtree.avoids_symlink_attacks:
            logger.error(
                "Safe rmtree is unavailable on this platform"
            )
            return False

        try:
            needs_unfreeze = not os.access(safe_path, os.W_OK)
        except OSError:
            needs_unfreeze = False
        if needs_unfreeze:
            if not unfreeze_game_cache(game, dry_run=False):
                logger.error(
                    "Cannot unfreeze cache before clearing AppID %s",
                    game.app_id,
                )
                return False
            safe_path = validate_cache_path(game.library_path, game.app_id)
            if not safe_path.exists() or not safe_path.is_dir():
                game.cache_size = 0
                game.shadercache_path = None
                game.is_frozen = False
                return True

        shutil.rmtree(safe_path)
    except FileNotFoundError:
        if (
            safe_path is not None
            and not safe_path.exists()
            and not safe_path.is_symlink()
        ):
            game.cache_size = 0
            game.shadercache_path = None
            game.is_frozen = False
            return True
        logger.warning(
            "Cache disappeared during deletion for AppID %s",
            game.app_id,
        )
        return False
    except (UnsafePathError, PermissionError, OSError, ValueError):
        logger.exception(
            "Failed to clear cache for AppID %s", game.app_id
        )
        return False

    game.cache_size = 0
    game.shadercache_path = None
    game.is_frozen = False
    logger.info("Cache cleared for AppID %s", game.app_id)
    return True


def block_game_cache(game: Game, dry_run: bool = False) -> bool:
    """Replace game shadercache directory with a marker file."""
    try:
        safe_path = validate_cache_path(
            game.library_path, game.app_id, allow_file=True
        )
        if safe_path.is_symlink():
            return False

        if _is_our_marker(safe_path):
            if not dry_run:
                game.is_blocked = True
                game.is_frozen = False
            return True

        if safe_path.exists():
            if not safe_path.is_dir():
                return False
            if not is_safe_to_delete(
                safe_path, game.library_path, game.app_id
            ):
                return False

        if dry_run:
            logger.info(
                "Dry-run: would block cache for AppID %s", game.app_id
            )
            return True

        if safe_path.is_dir():
            if not clear_game_cache(game, dry_run=False):
                return False
            safe_path = validate_cache_path(
                game.library_path, game.app_id, allow_file=True
            )

        if safe_path.exists() or safe_path.is_symlink():
            return False

        with safe_path.open("xb") as marker_file:
            marker_file.write(CACHE_BLOCK_MARKER)

        game.is_blocked = True
        game.is_frozen = False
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
            "Failed to block cache for AppID %s", game.app_id
        )
        return False


def unblock_game_cache(game: Game, dry_run: bool = False) -> bool:
    """Remove our marker file and unblock shadercache."""
    safe_path: Path | None = None
    try:
        safe_path = validate_cache_path(
            game.library_path, game.app_id, allow_file=True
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
                "Dry-run: would unblock cache for AppID %s", game.app_id
            )
            return True

        safe_path = validate_cache_path(
            game.library_path, game.app_id, allow_file=True
        )
        if safe_path.is_symlink() or not _is_our_marker(safe_path):
            return False

        safe_path.unlink()
        game.is_blocked = False
        game.is_frozen = False
        game.cache_size = 0
        game.shadercache_path = None
        logger.info("Cache unblocked for AppID %s", game.app_id)
        return True
    except FileNotFoundError:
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
            "Failed to unblock cache for AppID %s", game.app_id
        )
        return False