from pathlib import Path
from steamshaderctl.core.cache import (
    block_game_cache,
    clear_game_cache,
    unblock_game_cache,
)
from steamshaderctl.models.game import Game
from steamshaderctl.core.scanner import scan_game_cache
from steamshaderctl.core.safety import CACHE_BLOCK_MARKER



def _create_mock_game(base_dir: Path, app_id: str = "999999") -> tuple[Game, Path]:
    cache_dir = base_dir / "steamapps" / "shadercache" / app_id
    cache_dir.mkdir(parents=True, exist_ok=True)
    (cache_dir / "shader.bin").write_bytes(b"0" * 1024)

    game = Game(
        app_id=app_id,
        name="Test Game",
        install_dir=base_dir / "steamapps" / "common" / "TestGame",
        library_path=base_dir,
        shadercache_path=cache_dir,
        cache_size=1024,
    )
    return game, cache_dir


def test_clear_game_cache_dry_run(tmp_path: Path) -> None:
    game, cache_dir = _create_mock_game(tmp_path)

    result = clear_game_cache(game, dry_run=True)

    assert result is True
    assert cache_dir.exists()
    assert (cache_dir / "shader.bin").exists()
    assert game.cache_size == 1024


def test_clear_game_cache_real_delete(tmp_path: Path) -> None:
    game, cache_dir = _create_mock_game(tmp_path)

    result = clear_game_cache(game, dry_run=False)

    assert result is True
    assert not cache_dir.exists()
    assert game.cache_size == 0
    assert game.shadercache_path is None


def test_clear_game_cache_unsafe_app_id(tmp_path: Path) -> None:
    game, _ = _create_mock_game(tmp_path, app_id="12345")
    game.app_id = "../common"

    result = clear_game_cache(game, dry_run=False)

    assert result is False


def test_block_game_cache(tmp_path: Path) -> None:
    game, cache_dir = _create_mock_game(tmp_path)

    result = block_game_cache(game)

    assert result is True
    assert cache_dir.is_file()
    assert not cache_dir.is_dir()
    assert game.is_blocked is True
    assert game.cache_size == 0

    scanned = scan_game_cache(game)
    assert scanned.is_blocked is True


def test_unblock_game_cache(tmp_path: Path) -> None:
    game, cache_dir = _create_mock_game(tmp_path)
    block_game_cache(game)

    result = unblock_game_cache(game)

    assert result is True
    assert not cache_dir.exists()
    assert game.is_blocked is False


def test_block_game_cache_idempotent(tmp_path: Path) -> None:
    game, cache_dir = _create_mock_game(tmp_path)

    assert block_game_cache(game) is True
    assert cache_dir.read_bytes() == CACHE_BLOCK_MARKER

    assert block_game_cache(game) is True
    assert cache_dir.is_file()
    assert cache_dir.read_bytes() == CACHE_BLOCK_MARKER
    assert game.is_blocked is True


def test_unknown_file_is_rejected(tmp_path: Path) -> None:
    game, cache_dir = _create_mock_game(tmp_path)
    (cache_dir / "shader.bin").unlink()
    cache_dir.rmdir()
    cache_dir.write_bytes(b"some important steam file")

    assert unblock_game_cache(game) is False
    assert block_game_cache(game) is False
    assert cache_dir.is_file()
    assert cache_dir.read_bytes() == b"some important steam file"


def test_symlink_cache_is_rejected(tmp_path: Path) -> None:
    game, cache_dir = _create_mock_game(tmp_path)
    (cache_dir / "shader.bin").unlink()
    cache_dir.rmdir()

    target_dir = tmp_path / "important_folder"
    target_dir.mkdir()
    (target_dir / "keep_me.txt").write_text("safe", encoding="utf-8")

    cache_dir.symlink_to(target_dir)

    assert clear_game_cache(game, dry_run=False) is False
    assert block_game_cache(game) is False
    assert unblock_game_cache(game) is False
    assert (target_dir / "keep_me.txt").exists()


def test_large_unknown_file_is_rejected(tmp_path: Path) -> None:
    game, cache_dir = _create_mock_game(tmp_path)
    (cache_dir / "shader.bin").unlink()
    cache_dir.rmdir()

    large_data = b"A" * (5 * 1024 * 1024)
    cache_dir.write_bytes(large_data)

    assert unblock_game_cache(game) is False
    assert block_game_cache(game) is False
    assert cache_dir.is_file()
    assert cache_dir.stat().st_size == len(large_data)


def test_block_game_cache_dry_run(tmp_path: Path) -> None:
    game, cache_dir = _create_mock_game(tmp_path)

    result = block_game_cache(game, dry_run=True)

    assert result is True
    assert cache_dir.is_dir()
    assert (cache_dir / "shader.bin").exists()
    assert game.is_blocked is False
    assert game.cache_size == 1024


def test_unblock_game_cache_dry_run(tmp_path: Path) -> None:
    game, cache_dir = _create_mock_game(tmp_path)
    assert block_game_cache(game, dry_run=False) is True

    result = unblock_game_cache(game, dry_run=True)

    assert result is True
    assert cache_dir.is_file()
    assert cache_dir.read_bytes() == CACHE_BLOCK_MARKER
    assert game.is_blocked is True