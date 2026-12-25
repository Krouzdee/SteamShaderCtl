from pathlib import Path
import vdf
from steamshaderctl.models.game import Game


def parse_manifest(manifest_path: Path, library_path: Path) -> Game | None:
    try:
        with manifest_path.open(encoding="utf-8") as f:
            data = vdf.load(f)
    except (OSError, UnicodeError, ValueError):
        return None

    app_state = data.get("AppState")
    if not isinstance(app_state, dict):
        return None

    app_id = app_state.get("appid")
    app_name = app_state.get("name")
    app_install_dir = app_state.get("installdir")

    if not app_id or not app_name or not app_install_dir:
        return None

    common_dir = (library_path / "steamapps" / "common").resolve()
    install_dir = (common_dir / str(app_install_dir)).resolve()

    if not install_dir.is_relative_to(common_dir):
        return None

    return Game(
        app_id=str(app_id),
        name=str(app_name),
        install_dir=install_dir,
        library_path=library_path,
    )

def find_installed_games(libraries: list[Path]) -> list[Game]:
    games: list[Game] = []

    for lib in libraries:
        steamapps = lib / "steamapps"
        if not steamapps.is_dir():
            continue

        for manifest in steamapps.glob("appmanifest_*.acf"):
            game = parse_manifest(manifest, lib)
            if game is not None:
                games.append(game)

    return games

