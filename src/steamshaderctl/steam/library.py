from pathlib import Path
import vdf

def find_steam_root() -> Path | None:
    steam_path = Path.home() / ".local" / "share" / "Steam"
    if steam_path.exists() and steam_path.is_dir():
        return steam_path

    alt_path = Path.home() / ".steam" / "steam"
    if alt_path.exists() and alt_path.is_dir():
        return alt_path.resolve()

    return None


def find_library_config(steam_root: Path) -> Path | None:
    paths = [
        steam_root / "steamapps" / "libraryfolders.vdf",
        steam_root / "config" / "libraryfolders.vdf",
    ]

    for path in paths:
        if path.is_file():
            return path

    return None


def find_steam_libraries(steam_root: Path) -> list[Path]:
    libraries: list[Path] = []

    if (steam_root / "steamapps").is_dir():
        libraries.append(steam_root)

    config_path = find_library_config(steam_root)

    if config_path is None:
        return libraries

    try:
        with config_path.open(encoding="utf-8") as file:
            data = vdf.load(file)
    except (OSError, UnicodeError, ValueError):
        return libraries

    folders = data.get("libraryfolders", {})

    for folder_info in folders.values():
        if not isinstance(folder_info, dict):
            continue

        raw_path = folder_info.get("path")

        if not isinstance(raw_path, str):
            continue

        library_path = Path(raw_path).expanduser()

        if not (library_path / "steamapps").is_dir():
            continue

        if library_path not in libraries:
            libraries.append(library_path)

    return libraries