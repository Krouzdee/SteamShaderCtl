from __future__ import annotations

import logging
from dataclasses import dataclass

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot

from steamshaderctl.core.cache import (
    block_game_cache,
    clear_game_cache,
    freeze_game_cache,
    unfreeze_game_cache,
    unblock_game_cache,
)
from steamshaderctl.core.scanner import scan_game_cache
from steamshaderctl.models.game import Game

LOGGER = logging.getLogger("steamshaderctl")


@dataclass(frozen=True)
class CacheJobResult:
    """Result of a cache operation for a single game."""

    app_id: str
    success: bool
    updated_game: Game
    operation: str  # "clear" | "block" | "unblock" | "freeze" | "unfreeze"


class _CacheJobSignals(QObject):
    """Signals emitted by a cache job."""

    finished = Signal(CacheJobResult)
    failed = Signal(str, str)  # (app_id, error_message)


class CacheJobRunnable(QRunnable):
    """Runnable that performs a cache operation off the GUI thread."""

    def __init__(self, game: Game, operation: str, dry_run: bool = False) -> None:
        super().__init__()
        self.setAutoDelete(True)
        self._game = game
        self._operation = operation
        self._dry_run = dry_run
        self.signals = _CacheJobSignals()

    @Slot()
    def run(self) -> None:
        app_id = self._game.app_id
        try:
            if self._operation == "clear":
                ok = clear_game_cache(self._game, dry_run=self._dry_run)
            elif self._operation == "block":
                ok = block_game_cache(self._game, dry_run=self._dry_run)
            elif self._operation == "unblock":
                ok = unblock_game_cache(self._game, dry_run=self._dry_run)
            elif self._operation == "freeze":
                ok = freeze_game_cache(self._game, dry_run=self._dry_run)
            elif self._operation == "unfreeze":
                ok = unfreeze_game_cache(self._game, dry_run=self._dry_run)
            else:
                raise ValueError(f"Unknown cache operation: {self._operation!r}")

            # Re-scan to get authoritative state (size, blocked flag, frozen flag, path).
            updated = scan_game_cache(self._game)
            self.signals.finished.emit(
                CacheJobResult(
                    app_id=app_id,
                    success=ok,
                    updated_game=updated,
                    operation=self._operation,
                )
            )
        except Exception as exc:  # pragma: no cover - defensive
            LOGGER.exception("Cache job failed for AppID %s", app_id)
            self.signals.failed.emit(app_id, str(exc))


class CacheJobRunner:
    """Tiny facade around QThreadPool for scheduling cache jobs."""

    def __init__(self, max_threads: int = 4) -> None:
        self._pool = QThreadPool.globalInstance()
        self._pool.setMaxThreadCount(max(1, max_threads))

    def submit(
        self,
        game: Game,
        operation: str,
        on_finished,
        on_failed,
        dry_run: bool = False,
    ) -> None:
        job = CacheJobRunnable(game, operation, dry_run=dry_run)
        job.signals.finished.connect(on_finished)
        job.signals.failed.connect(on_failed)
        self._pool.start(job)

    @property
    def active_count(self) -> int:
        return self._pool.activeThreadCount()