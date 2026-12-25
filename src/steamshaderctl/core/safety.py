
import os
import re
from pathlib import Path


CACHE_BLOCK_MARKER = b"SteamShaderCtl cache block\n"


class UnsafePathError(Exception):
    """Raised when a filesystem path is unsafe."""


def validate_app_id(app_id: str) -> str:
    """Validate Steam AppID."""

    if not isinstance(app_id, str):
        raise UnsafePathError("AppID must be a string.")

    if not re.fullmatch(r"[0-9]+", app_id):
        raise UnsafePathError(f"Invalid AppID: {app_id!r}")

    return app_id


def validate_cache_path(
    library_path: Path,
    app_id: str,
    allow_file: bool = False,
) -> Path:
    """Validate and return a safe shadercache path."""

    app_id = validate_app_id(app_id)

    try:
        library = library_path.resolve(strict=True)

        if not library.is_dir():
            raise UnsafePathError(
                "Steam library is not a directory."
            )

        steamapps = library / "steamapps"

        if steamapps.is_symlink() or not steamapps.is_dir():
            raise UnsafePathError(
                "Invalid steamapps directory."
            )

        steamapps = steamapps.resolve(strict=True)

        if not steamapps.is_relative_to(library):
            raise UnsafePathError(
                "steamapps is outside Steam library."
            )

        shadercache = steamapps / "shadercache"

        if (
            shadercache.is_symlink()
            or not shadercache.is_dir()
        ):
            raise UnsafePathError(
                "Invalid shadercache directory."
            )

        shadercache = shadercache.resolve(strict=True)

        if not shadercache.is_relative_to(steamapps):
            raise UnsafePathError(
                "Invalid shadercache location."
            )

        cache_path = shadercache / app_id

        if cache_path.is_symlink():
            raise UnsafePathError(
                "Cache path cannot be a symlink."
            )

        if cache_path.exists() and not cache_path.is_dir():
            if not (allow_file and cache_path.is_file()):
                raise UnsafePathError(
                    "Cache path is not a directory."
                )

        return cache_path

    except OSError as error:
        raise UnsafePathError(
            f"Cannot validate cache path: {error}"
        ) from error


def is_safe_to_delete(
    cache_path: Path,
    library_path: Path,
    app_id: str,
) -> bool:
    """Check whether a cache directory is safe to delete."""

    try:
        expected_path = validate_cache_path(
            library_path,
            app_id,
        )

        if cache_path.is_symlink():
            return False

        normalized_target = Path(
            os.path.abspath(cache_path)
        )

        return normalized_target == expected_path

    except (UnsafePathError, OSError, ValueError):
        return False
