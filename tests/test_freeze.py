from __future__ import annotations

import os
import stat
import sys
from pathlib import Path

import pytest

from steamshaderctl.core.cache import (
    block_game_cache,
    clear_game_cache,
    freeze_game_cache,
    unfreeze_game_cache,
)
from steamshaderctl.core.scanner import scan_game_cache
from steamshaderctl.models.game import Game


_ROOT_OR_WIN = os.name != "posix" or (
    hasattr(os, "geteuid") and os.geteuid() == 0
)


def _make_game(tmp_path: Path, app_id: str = "12345") -> tuple[Game, Path]:
    library = tmp_path / "library"
    steamapps = library / "steamapps"
    shadercache = steamapps / "shadercache"
    cache_dir = shadercache / app_id
    cache_dir.mkdir(parents=True)
    (cache_dir / "file1.bin").write_bytes(b"x" * 100)
    sub = cache_dir / "subdir"
    sub.mkdir()
    (sub / "file2.bin").write_bytes(b"y" * 50)
    game = Game(
        app_id=app_id,
        name="Test Game",
        install_dir=steamapps / "common" / "test",
        library_path=library,
    )
    return game, cache_dir


# ---------------------------------------------------------------------------
# freeze / unfreeze
# ---------------------------------------------------------------------------


@pytest.mark.skipif(_ROOT_OR_WIN, reason="requires unprivileged POSIX user")
def test_freeze_sets_readonly_permissions(tmp_path: Path) -> None:
    game, cache_dir = _make_game(tmp_path)

    assert freeze_game_cache(game, dry_run=False) is True
    assert game.is_frozen is True

    assert stat.S_IMODE(cache_dir.stat().st_mode) == 0o555
    assert (
        stat.S_IMODE((cache_dir / "file1.bin").stat().st_mode) == 0o444
    )
    assert stat.S_IMODE((cache_dir / "subdir").stat().st_mode) == 0o555
    assert (
        stat.S_IMODE((cache_dir / "subdir" / "file2.bin").stat().st_mode)
        == 0o444
    )


@pytest.mark.skipif(_ROOT_OR_WIN, reason="requires unprivileged POSIX user")
def test_unfreeze_restores_permissions(tmp_path: Path) -> None:
    game, cache_dir = _make_game(tmp_path)
    assert freeze_game_cache(game, dry_run=False) is True

    assert unfreeze_game_cache(game, dry_run=False) is True
    assert game.is_frozen is False

    assert stat.S_IMODE(cache_dir.stat().st_mode) == 0o755
    assert (
        stat.S_IMODE((cache_dir / "file1.bin").stat().st_mode) == 0o644
    )
    assert stat.S_IMODE((cache_dir / "subdir").stat().st_mode) == 0o755
    assert (
        stat.S_IMODE((cache_dir / "subdir" / "file2.bin").stat().st_mode)
        == 0o644
    )


def test_freeze_dry_run_does_not_change_state(tmp_path: Path) -> None:
    game, cache_dir = _make_game(tmp_path)
    original_mode = stat.S_IMODE(cache_dir.stat().st_mode)

    assert freeze_game_cache(game, dry_run=True) is True
    assert game.is_frozen is False
    assert stat.S_IMODE(cache_dir.stat().st_mode) == original_mode


def test_unfreeze_on_missing_cache_is_safe(tmp_path: Path) -> None:
    game, cache_dir = _make_game(tmp_path)
    import shutil
    shutil.rmtree(cache_dir)

    assert unfreeze_game_cache(game, dry_run=False) is True
    assert game.is_frozen is False


def test_unfreeze_on_unfrozen_cache_is_noop(tmp_path: Path) -> None:
    game, cache_dir = _make_game(tmp_path)
    assert unfreeze_game_cache(game, dry_run=False) is True
    assert game.is_frozen is False


def test_freeze_on_missing_cache_fails(tmp_path: Path) -> None:
    game, cache_dir = _make_game(tmp_path)
    import shutil
    shutil.rmtree(cache_dir)

    assert freeze_game_cache(game, dry_run=False) is False


def test_freeze_on_blocked_cache_fails(tmp_path: Path) -> None:
    game, cache_dir = _make_game(tmp_path)
    assert block_game_cache(game, dry_run=False) is True
    assert game.is_blocked is True

    # Re-create a fresh Game object pointing at the same library.
    fresh = Game(
        app_id=game.app_id,
        name=game.name,
        install_dir=game.install_dir,
        library_path=game.library_path,
    )
    assert freeze_game_cache(fresh, dry_run=False) is False


# ---------------------------------------------------------------------------
# Integration: clear / block must handle frozen caches
# ---------------------------------------------------------------------------


@pytest.mark.skipif(_ROOT_OR_WIN, reason="requires unprivileged POSIX user")
def test_clear_frozen_cache_auto_unfreezes(tmp_path: Path) -> None:
    game, cache_dir = _make_game(tmp_path)
    assert freeze_game_cache(game, dry_run=False) is True
    assert game.is_frozen is True

    assert clear_game_cache(game, dry_run=False) is True
    assert not cache_dir.exists()
    assert game.cache_size == 0
    assert game.shadercache_path is None
    assert game.is_frozen is False


@pytest.mark.skipif(_ROOT_OR_WIN, reason="requires unprivileged POSIX user")
def test_block_frozen_cache_auto_unfreezes(tmp_path: Path) -> None:
    game, cache_dir = _make_game(tmp_path)
    assert freeze_game_cache(game, dry_run=False) is True

    assert block_game_cache(game, dry_run=False) is True
    assert game.is_blocked is True
    assert game.is_frozen is False
    assert cache_dir.is_file()
    assert not cache_dir.is_dir()



# ---------------------------------------------------------------------------
# Scanner
# ---------------------------------------------------------------------------


@pytest.mark.skipif(_ROOT_OR_WIN, reason="requires unprivileged POSIX user")
def test_scanner_detects_frozen_cache(tmp_path: Path) -> None:
    game, cache_dir = _make_game(tmp_path)
    assert freeze_game_cache(game, dry_run=False) is True

    fresh = Game(
        app_id=game.app_id,
        name=game.name,
        install_dir=game.install_dir,
        library_path=game.library_path,
    )
    scanned = scan_game_cache(fresh)

    assert scanned.is_frozen is True
    assert scanned.is_blocked is False
    assert scanned.cache_size > 0
    assert scanned.shadercache_path == cache_dir


def test_scanner_active_cache_is_not_frozen(tmp_path: Path) -> None:
    game, _cache_dir = _make_game(tmp_path)
    scanned = scan_game_cache(game)

    assert scanned.is_frozen is False
    assert scanned.is_blocked is False
    assert scanned.cache_size > 0


def test_scanner_blocked_cache_is_not_frozen(tmp_path: Path) -> None:
    game, cache_dir = _make_game(tmp_path)
    assert block_game_cache(game, dry_run=False) is True

    fresh = Game(
        app_id=game.app_id,
        name=game.name,
        install_dir=game.install_dir,
        library_path=game.library_path,
    )
    scanned = scan_game_cache(fresh)

    assert scanned.is_blocked is True
    assert scanned.is_frozen is False