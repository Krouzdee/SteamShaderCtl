# SteamShaderCtl

A lightweight, safe per-game Steam shader cache (`shadercache`) manager, freezer, and blocker for Linux, built with Python and PySide6.

![SteamShaderCtl Preview](assets/preview.png)

## Why SteamShaderCtl?
On Linux, Steam's **Shader Pre-Caching** often downloads gigabytes of Vulkan shaders for every installed game — even for titles you rarely play or games that don't benefit from it. Steam only provides a global toggle for the entire library.

**SteamShaderCtl** gives you granular per-game control:
- **Inspect:** Automatically scans all Steam libraries (`libraryfolders.vdf`, including secondary SSDs and HDDs) and calculates exact `shadercache` sizes per game.
- **Clean:** Safely deletes shader cache directories for selected games with dry-run preview and confirmation dialogs.
- **Freeze / Unfreeze:** Keeps already downloaded shaders intact while recursively removing write permissions (`0o555` / `0o444`), letting games use existing caches without Steam re-downloading or overwriting them on every launch.
- **Block / Unblock:** Replaces a game's `shadercache/<AppID>` folder with a verified marker file (`SteamShaderCtl cache block`), preventing Steam from downloading shader updates for that specific title while keeping shader pre-caching enabled for others.

> **Note on Steam Behavior:**
> - When Steam attempts to download or update shaders for a **Blocked** or **Frozen** game, it will display a **"Disk write error"** in the Downloads tab. This is expected — Steam cannot write to the cache directory and skips the download without affecting the game itself. Simply dismiss the item in Steam's download queue.
> - After **Unblocking** a game, launch it once to trigger shader pre-caching again.
> - If a **Frozen** game receives a major patch, temporarily **Unfreeze** it so Steam can update its shader cache, then freeze it again.

## Safety
- Strict path validation (`resolve()` + `is_relative_to()`) preventing directory traversal outside `steamapps/shadercache`.
- Symlink attack protection (`is_symlink()`, `follow_symlinks=False`, `shutil.rmtree.avoids_symlink_attacks`).
- Marker verification by file size and exact byte signature before unblocking, ensuring unknown files are never touched.

## Installation & Usage

### Arch Linux / CachyOS (System-wide via PKGBUILD)
Installs `steamshaderctl` globally and adds an application launcher entry without needing a manual virtual environment:

```bash
git clone https://github.com/Krouzdee/SteamShaderCtl.git
cd SteamShaderCtl/packaging
updpkgsums
makepkg -si

# After installation, you can safely remove the cloned SteamShaderCtl directory.
```


Once installed, launch it from your application menu or run `steamshaderctl` in any terminal. To uninstall later:
```bash
sudo pacman -R steamshaderctl
```

### Other Linux Distributions (Run from source)
Requires Python 3.12+, `PySide6`, and `vdf`:

```bash
git clone https://github.com/Krouzdee/SteamShaderCtl.git
cd SteamShaderCtl

python -m venv .venv
source .venv/bin/activate  # or source .venv/bin/activate.fish for fish shell

pip install PySide6 vdf
pip install -e .

steamshaderctl  # or python -m steamshaderctl.main
```
