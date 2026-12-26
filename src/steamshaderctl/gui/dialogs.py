from __future__ import annotations

from collections.abc import Iterable

from PySide6.QtWidgets import QMessageBox, QWidget

from steamshaderctl.models.game import Game


def _format_size(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024
    return f"{value:.1f} TB"


def confirm_clear(parent: QWidget, games: Iterable[Game]) -> bool:
    """Ask the user to confirm clearing shader cache for selected games."""
    games = list(games)
    if not games:
        return False

    total = sum(g.cache_size for g in games)

    if len(games) == 1:
        title = "Clear shader cache?"
        text = (
            f"Clear shader cache for <b>{games[0].name}</b> "
            f"(AppID {games[0].app_id})?"
        )
    else:
        title = "Clear shader cache for multiple games?"
        text = f"Clear shader cache for <b>{len(games)} games</b>?"

    detail = (
        f"This will free approximately <b>{_format_size(total)}</b> of disk space.\n"
        "Games may stutter on first launch until the cache is rebuilt."
    )

    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Warning)
    box.setWindowTitle(title)
    box.setText(text)
    box.setInformativeText(detail)
    box.setStandardButtons(
        QMessageBox.StandardButton.Cancel | QMessageBox.StandardButton.Ok
    )
    box.setDefaultButton(QMessageBox.StandardButton.Cancel)
    ok_button = box.button(QMessageBox.StandardButton.Ok)
    if ok_button is not None:
        ok_button.setText("Clear")
    return box.exec() == QMessageBox.StandardButton.Ok


def confirm_block(parent: QWidget, games: Iterable[Game]) -> bool:
    """Ask the user to confirm blocking shader cache for selected games."""
    games = list(games)
    if not games:
        return False

    total = sum(g.cache_size for g in games)

    if len(games) == 1:
        text = (
            f"Block shader cache for <b>{games[0].name}</b> "
            f"(AppID {games[0].app_id})?"
        )
    else:
        text = f"Block shader cache for <b>{len(games)} games</b>?"

    detail = (
        f"This will delete <b>{_format_size(total)}</b> of cache data and prevent "
        "Steam from writing new shader data."
    )

    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Question)
    box.setWindowTitle("Block shader cache?")
    box.setText(text)
    box.setInformativeText(detail)
    box.setStandardButtons(
        QMessageBox.StandardButton.Cancel | QMessageBox.StandardButton.Ok
    )
    box.setDefaultButton(QMessageBox.StandardButton.Cancel)
    ok_button = box.button(QMessageBox.StandardButton.Ok)
    if ok_button is not None:
        ok_button.setText("Block")
    return box.exec() == QMessageBox.StandardButton.Ok