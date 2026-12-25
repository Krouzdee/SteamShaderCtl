from __future__ import annotations

import logging

from PySide6.QtCore import QObject, Signal, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
    QHeaderView,
    QAbstractItemView,
)

from steamshaderctl.core.scanner import scan_games_cache
from steamshaderctl.models.game import Game
from steamshaderctl.steam.library import (
    find_steam_libraries,
    find_steam_root,
)
from steamshaderctl.steam.manifests import find_installed_games


LOGGER = logging.getLogger("steamshaderctl")

SYSTEM_TOOL_KEYWORDS = (
    "proton",
    "steam linux runtime",
    "steam runtime",
    "pressure-vessel",
    "soldier",
    "sniper",
    "scout",
)


class LogEmitter(QObject):
    message = Signal(str)


class QtLogHandler(logging.Handler):
    def __init__(self, emitter):
        super().__init__()
        self.emitter = emitter
        self.setFormatter(
            logging.Formatter(
                "%(asctime)s | %(levelname)-8s | %(message)s",
                datefmt="%H:%M:%S",
            )
        )

    def emit(self, record):
        try:
            self.emitter.message.emit(self.format(record))
        except Exception:
            self.handleError(record)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.games = []
        self._log_emitter = LogEmitter(self)
        self._log_emitter.message.connect(self._append_log)
        self._qt_log_handler = QtLogHandler(self._log_emitter)
        LOGGER.addHandler(self._qt_log_handler)

        self.setWindowTitle("SteamShaderCtl")
        self.resize(1180, 760)
        self.setMinimumSize(900, 600)

        self._setup_ui()
        self.load_games()

    def _setup_ui(self):
        central = QWidget(self)
        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        root_layout.addWidget(self._create_sidebar())

        self.pages = QStackedWidget()
        self.pages.addWidget(self._create_library_page())
        self.pages.addWidget(self._create_info_page())
        root_layout.addWidget(self.pages, 1)

        self.setCentralWidget(central)
        self._switch_page(0)

    def _create_sidebar(self):
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(220)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 22, 16, 18)
        layout.setSpacing(10)

        brand = QLabel("SteamShaderCtl")
        brand.setObjectName("Brand")
        layout.addWidget(brand)

        subtitle = QLabel("SHADER CACHE MANAGER")
        subtitle.setObjectName("SidebarSubtitle")
        layout.addWidget(subtitle)
        layout.addSpacing(24)

        self.library_nav = QPushButton("  Game Library")
        self.library_nav.setObjectName("NavButton")
        self.library_nav.setCheckable(True)
        self.library_nav.clicked.connect(lambda: self._switch_page(0))
        layout.addWidget(self.library_nav)

        self.info_nav = QPushButton("  Logs / About")
        self.info_nav.setObjectName("NavButton")
        self.info_nav.setCheckable(True)
        self.info_nav.clicked.connect(lambda: self._switch_page(1))
        layout.addWidget(self.info_nav)

        layout.addStretch()

        stats = QFrame()
        stats.setObjectName("StatsCard")
        stats_layout = QVBoxLayout(stats)
        stats_layout.setContentsMargins(13, 13, 13, 13)
        stats_layout.setSpacing(7)

        stats_title = QLabel("TOTAL CACHE")
        stats_title.setObjectName("StatsTitle")
        stats_layout.addWidget(stats_title)

        self.cache_size_label = QLabel("0 B")
        self.cache_size_label.setObjectName("CacheTotal")
        stats_layout.addWidget(self.cache_size_label)

        self.games_count_label = QLabel("Games: 0")
        self.games_count_label.setObjectName("StatsCaption")
        stats_layout.addWidget(self.games_count_label)

        layout.addWidget(stats)
        return sidebar

    def _create_library_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(16)

        heading = QLabel("Game Library")
        heading.setObjectName("PageTitle")
        layout.addWidget(heading)

        description = QLabel(
            "View shader cache of installed games and manage it."
        )
        description.setObjectName("PageDescription")
        layout.addWidget(description)

        filters = QHBoxLayout()
        filters.setSpacing(12)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("SearchInput")
        self.search_input.setPlaceholderText("Search game by name or AppID...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(self._populate_table)
        filters.addWidget(self.search_input, 1)

        self.hide_system_checkbox = QCheckBox(
            "Hide system tools"
        )
        self.hide_system_checkbox.setChecked(True)
        self.hide_system_checkbox.stateChanged.connect(self._populate_table)
        filters.addWidget(self.hide_system_checkbox)

        layout.addLayout(filters)

        self.games_table = QTableWidget(0, 5)
        self.games_table.setObjectName("GamesTable")
        self.games_table.setHorizontalHeaderLabels(
            ["Name", "AppID", "Library", "Cache Size", "Status"]
        )
        self.games_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.games_table.setSelectionMode(
            QAbstractItemView.SelectionMode.ExtendedSelection
        )
        self.games_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.games_table.setAlternatingRowColors(True)
        self.games_table.setShowGrid(False)
        self.games_table.verticalHeader().setVisible(False)

        header = self.games_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)

        layout.addWidget(self.games_table, 1)

        actions = QHBoxLayout()
        actions.setSpacing(9)

        self.clear_button = QPushButton("Clear Cache")
        self.clear_button.setObjectName("DangerButton")
        self.clear_button.setEnabled(False)
        self.clear_button.setToolTip("Will be connected in stage 2")
        actions.addWidget(self.clear_button)

        self.block_button = QPushButton("Block")
        self.block_button.setEnabled(False)
        self.block_button.setToolTip("Will be connected in stage 2")
        actions.addWidget(self.block_button)

        self.unblock_button = QPushButton("Unblock")
        self.unblock_button.setEnabled(False)
        self.unblock_button.setToolTip("Will be connected in stage 2")
        actions.addWidget(self.unblock_button)

        actions.addStretch()

        self.refresh_button = QPushButton("Refresh List")
        self.refresh_button.setObjectName("PrimaryButton")
        self.refresh_button.clicked.connect(self.load_games)
        actions.addWidget(self.refresh_button)

        layout.addLayout(actions)
        return page

    def _create_info_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)

        heading = QLabel("Logs / About")
        heading.setObjectName("PageTitle")
        layout.addWidget(heading)

        about = QLabel(
            "SteamShaderCtl is a utility for viewing and selectively "
            "managing Steam shader cache.\n"
            "Filesystem operations are performed by separate "
            "core modules of the application."
        )
        about.setObjectName("PageDescription")
        about.setWordWrap(True)
        layout.addWidget(about)

        logs_heading = QLabel("Application Log")
        logs_heading.setObjectName("SectionTitle")
        layout.addWidget(logs_heading)

        self.log_view = QTextEdit()
        self.log_view.setObjectName("LogView")
        self.log_view.setReadOnly(True)
        self.log_view.setPlaceholderText(
            "Application messages will appear here..."
        )
        layout.addWidget(self.log_view, 1)
        return page

    def _switch_page(self, index):
        self.pages.setCurrentIndex(index)
        self.library_nav.setChecked(index == 0)
        self.info_nav.setChecked(index == 1)

    def load_games(self):
        self.refresh_button.setEnabled(False)
        self.refresh_button.setText("Loading...")

        try:
            steam_root = find_steam_root()
            if steam_root is None:
                self.games = []
                LOGGER.warning("Steam installation was not found.")
                self._populate_table()
                QMessageBox.information(
                    self,
                    "Steam Not Found",
                    "Could not locate a standard Steam installation.\n"
                    "Check the Steam location and try refreshing again.",
                )
                return

            libraries = find_steam_libraries(steam_root)
            games = find_installed_games(libraries)
            self.games = scan_games_cache(games)

            LOGGER.info(
                "Loaded %d games from %d Steam libraries.",
                len(self.games),
                len(libraries),
            )
            self._populate_table()
            self._update_cache_summary()

        except Exception:
            LOGGER.exception("Failed to load Steam games.")
            QMessageBox.critical(
                self,
                "Load Error",
                "Failed to load game list. "
                "Details are available on the logs page.",
            )
        finally:
            self.refresh_button.setEnabled(True)
            self.refresh_button.setText("Refresh List")

    def _populate_table(self, *_args):
        if not hasattr(self, "games_table"):
            return

        search_text = self.search_input.text().strip().casefold()
        hide_system = self.hide_system_checkbox.isChecked()

        visible_games = []
        for game in self.games:
            if hide_system and self._is_system_tool(game):
                continue

            searchable = f"{game.name} {game.app_id}".casefold()
            if search_text and search_text not in searchable:
                continue

            visible_games.append(game)

        self.games_table.setRowCount(0)

        for game in visible_games:
            row = self.games_table.rowCount()
            self.games_table.insertRow(row)

            name_item = QTableWidgetItem(game.name)
            name_item.setData(Qt.ItemDataRole.UserRole, game.app_id)

            app_id_item = QTableWidgetItem(game.app_id)
            library_item = QTableWidgetItem(game.library_path.name)
            library_item.setToolTip(str(game.library_path))
            size_item = QTableWidgetItem(self._format_size(game.cache_size))
            size_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )

            status_text = "Blocked" if game.is_blocked else "Active"
            status_item = QTableWidgetItem(status_text)
            status_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            status_item.setForeground(
                QColor("#ff5555")
                if game.is_blocked
                else QColor("#50fa7b")
            )

            for column, item in enumerate(
                (name_item, app_id_item, library_item, size_item, status_item)
            ):
                self.games_table.setItem(row, column, item)

        self.games_count_label.setText(f"Games: {len(self.games)}")
        self._update_cache_summary()

    def _update_cache_summary(self):
        total_size = sum(game.cache_size for game in self.games)
        self.cache_size_label.setText(self._format_size(total_size))

    def _is_system_tool(self, game):
        name = game.name.casefold()
        return any(keyword in name for keyword in SYSTEM_TOOL_KEYWORDS)

    @staticmethod
    def _format_size(size):
        value = float(size)
        units = ("B", "KB", "MB", "GB", "TB")

        for unit in units:
            if value < 1024 or unit == units[-1]:
                return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
            value /= 1024

        return f"{value:.1f} TB"

    def _append_log(self, message):
        self.log_view.append(message)

    def closeEvent(self, event):
        LOGGER.removeHandler(self._qt_log_handler)
        self._qt_log_handler.close()
        super().closeEvent(event)