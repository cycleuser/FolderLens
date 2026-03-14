"""
FolderLens: A modern file and folder navigation, management and search tool.
版本号：1.0.0

FolderLens: 现代操作系统下基于语义检索思想实现的复合文件夹与文件遍历管理与快速检索工具
Version: 1.0.0
"""

import importlib.metadata
import platform
import subprocess
import sys
import time
import os

from PySide6.QtCore import (
    QCoreApplication, QDir, QObject, QRunnable, QThreadPool, Qt, QTranslator, Signal
)
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QFileSystemModel, QHeaderView, QLabel, 
    QLineEdit, QMainWindow, QMenu, QMessageBox, QPushButton, QTreeWidget, 
    QTreeWidgetItem, QTreeWidgetItemIterator, QToolBar, QVBoxLayout, QHBoxLayout, QWidget
)


def get_package_dir():
    """Get the package directory path."""
    return os.path.dirname(os.path.abspath(__file__))


def open_file(path: str) -> None:
    """Open a file with the system's default application (cross-platform)."""
    system = platform.system()
    if system == "Windows":
        import webbrowser
        webbrowser.open(path)
    elif system == "Darwin":
        subprocess.run(["open", path])
    else:
        subprocess.run(["xdg-open", path])


class SizeCalculatorSignals(QObject):
    """Signals for SizeCalculator."""
    size_computed = Signal(str, object)


class SizeCalculator(QRunnable):
    """Background task to calculate folder size."""

    def __init__(self, path: str):
        super().__init__()
        self.path = path
        self.signals = SizeCalculatorSignals()

    def run(self):
        total_size = self._calculate_folder_size(self.path)
        self.signals.size_computed.emit(self.path, total_size)

    def _calculate_folder_size(self, path: str) -> int:
        total = 0
        for root, dirs, files in os.walk(path):
            for f in files:
                fp = os.path.join(root, f)
                if os.path.exists(fp):
                    try:
                        total += os.path.getsize(fp)
                    except OSError:
                        pass
        return total


class FileTreeWidgetItem(QTreeWidgetItem):
    """Custom tree widget item with proper size sorting."""

    def __lt__(self, other):
        if not isinstance(other, FileTreeWidgetItem):
            return super().__lt__(other)
        column = self.treeWidget().sortColumn()
        if column == 3:
            my_size = self.data(3, Qt.UserRole) or 0
            other_size = other.data(3, Qt.UserRole) or 0
            return my_size < other_size
        return self.text(column).lower() < other.text(column).lower()


class FileTreeWidget(QTreeWidget):
    """Tree widget for displaying file system with async size calculation."""

    COLUMN_NAME = 0
    COLUMN_TYPE = 1
    COLUMN_MODIFIED = 2
    COLUMN_SIZE = 3

    def __init__(self, parent=None):
        super().__init__(parent)
        self.working_dir = os.getcwd()
        self.setColumnCount(4)
        self.setExpandsOnDoubleClick(False)
        self.itemExpanded.connect(self._on_item_expanded)
        self.setHeaderLabels([
            QCoreApplication.translate("FileTreeWidget", "Name"),
            QCoreApplication.translate("FileTreeWidget", "Type"),
            QCoreApplication.translate("FileTreeWidget", "Modified"),
            QCoreApplication.translate("FileTreeWidget", "Size")
        ])
        self.header().setSectionResizeMode(QHeaderView.Interactive)
        self.thread_pool = QThreadPool()
        self.size_cache = {}
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._open_context_menu)
        self.setSortingEnabled(True)
        self.header().sectionClicked.connect(
            lambda column: self.sortByColumn(column, self.header().sortIndicatorOrder())
        )

    def populate(self, path: str | None = None, parent_item: QTreeWidgetItem | None = None):
        """Populate the tree with files and folders from the given path."""
        if path is None:
            path = self.working_dir
        try:
            for entry in os.scandir(path):
                item = FileTreeWidgetItem()
                item.setText(self.COLUMN_NAME, entry.name)
                item.setText(self.COLUMN_TYPE, "Directory" if entry.is_dir() else "File")
                item.setData(self.COLUMN_NAME, Qt.UserRole, entry.path)

                modified_time = time.strftime(
                    '%Y-%m-%d %H:%M:%S',
                    time.localtime(entry.stat().st_mtime)
                )
                item.setText(self.COLUMN_MODIFIED, modified_time)

                if entry.is_dir():
                    item.setText(self.COLUMN_SIZE, QCoreApplication.translate("FileTreeWidget", "Loading..."))
                    item.setData(self.COLUMN_SIZE, Qt.UserRole, 0)
                    calculator = SizeCalculator(entry.path)
                    calculator.signals.size_computed.connect(self._update_folder_size)
                    self.thread_pool.start(calculator)
                    item.setExpanded(False)
                else:
                    try:
                        size = os.path.getsize(entry.path)
                        item.setText(self.COLUMN_SIZE, self._human_readable_size(size))
                        item.setData(self.COLUMN_SIZE, Qt.UserRole, size)
                    except OSError:
                        pass

                if parent_item:
                    parent_item.addChild(item)
                else:
                    self.addTopLevelItem(item)
        except PermissionError:
            pass

    def _on_item_expanded(self, item: QTreeWidgetItem):
        """Lazy-load children when directory is expanded."""
        if item.childCount() == 0:
            path = item.data(self.COLUMN_NAME, Qt.UserRole)
            self.populate(path, parent_item=item)

    def _update_folder_size(self, path: str, size: int):
        """Update the folder size display after calculation."""
        iterator = QTreeWidgetItemIterator(self)
        while iterator.value():
            item = iterator.value()
            if item.data(self.COLUMN_NAME, Qt.UserRole) == path:
                item.setText(self.COLUMN_SIZE, self._human_readable_size(size))
                item.setData(self.COLUMN_SIZE, Qt.UserRole, size)
                break
            iterator += 1

    def _human_readable_size(self, size: int | float, decimal_places: int = 2) -> str:
        """Convert bytes to human-readable format."""
        for unit in ['B', 'KB', 'MB', 'GB', 'TB', 'PB']:
            if size < 1024.0:
                return f"{size:.{decimal_places}f} {unit}"
            size /= 1024.0
        return f"{size:.{decimal_places}f} PB"

    def setPath(self, new_path: str):
        """Set the root path and repopulate the tree."""
        self.working_dir = new_path
        self.clear()
        self.populate(new_path)

    def _open_context_menu(self, position):
        """Show context menu for file operations."""
        item = self.itemAt(position)
        if item:
            menu = QMenu(self)
            open_action = menu.addAction(QCoreApplication.translate("FileTreeWidget", "Open"))
            delete_action = menu.addAction(QCoreApplication.translate("FileTreeWidget", "Delete"))
            action = menu.exec(self.viewport().mapToGlobal(position))
            if action == open_action:
                self._open_item(item)
            elif action == delete_action:
                self._delete_item(item)

    def _open_item(self, item: QTreeWidgetItem):
        """Open a file or expand a directory."""
        file_path = item.data(self.COLUMN_NAME, Qt.UserRole)
        if item.text(self.COLUMN_TYPE) == QCoreApplication.translate("FileTreeWidget", "Directory"):
            item.setExpanded(not item.isExpanded())
            if item.childCount() == 0:
                self.populate(file_path, parent_item=item)
        else:
            open_file(file_path)

    def _delete_item(self, item: QTreeWidgetItem):
        """Delete a file or empty directory."""
        file_path = item.data(self.COLUMN_NAME, Qt.UserRole)
        confirm = QMessageBox.question(
            self,
            QCoreApplication.translate("FileTreeWidget", "Delete Confirmation"),
            QCoreApplication.translate("FileTreeWidget", "Sure to Delete '{}' ?").format(file_path)
        )
        if confirm == QMessageBox.Yes:
            try:
                if os.path.isdir(file_path):
                    os.rmdir(file_path)
                else:
                    os.remove(file_path)
                parent = item.parent()
                if parent:
                    parent.removeChild(item)
                else:
                    index = self.indexOfTopLevelItem(item)
                    self.takeTopLevelItem(index)
            except Exception as e:
                QMessageBox.warning(
                    self,
                    QCoreApplication.translate("FileTreeWidget", "Delete Error"),
                    QCoreApplication.translate("FileTreeWidget", "Fail to Delete '{}': {}").format(file_path, e)
                )

    def retranslateUi(self):
        """Update UI text after language change."""
        self.setHeaderLabels([
            QCoreApplication.translate("FileTreeWidget", "Name"),
            QCoreApplication.translate("FileTreeWidget", "Type"),
            QCoreApplication.translate("FileTreeWidget", "Modified"),
            QCoreApplication.translate("FileTreeWidget", "Size")
        ])


class FolderLens(QMainWindow):
    """Main application window for FolderLens."""

    def __init__(self):
        super().__init__()
        self.working_dir = os.getcwd()
        self.translator = QTranslator(self)
        self._init_ui()

    def _init_ui(self):
        """Initialize the user interface."""
        self.setWindowTitle(
            QCoreApplication.translate("FolderLens", "FolderLens: A tool to show the details of folders, then sort and search.")
        )
        self.setGeometry(100, 100, 800, 600)

        base_layout = QVBoxLayout()
        button_layout = QHBoxLayout()

        self.working_dir_input = QLineEdit(self.working_dir)
        self.working_dir_input.returnPressed.connect(self._change_working_dir)

        self.model = QFileSystemModel()
        self.model.setRootPath(self.working_dir)
        self.model.setFilter(QDir.NoDotAndDotDot | QDir.AllDirs | QDir.Files)

        self.file_tree = FileTreeWidget()
        self.file_tree.setItemsExpandable(True)

        base_layout.addWidget(self.file_tree)

        self.open_path_button = QPushButton(QCoreApplication.translate("FolderLens", "Open Path"))
        self.open_path_button.clicked.connect(self._open_path)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(QCoreApplication.translate("FolderLens", "Enter file/folder name"))
        self.search_input.returnPressed.connect(self._perform_search)

        self.search_button = QPushButton(QCoreApplication.translate("FolderLens", "Search"))
        self.search_button.clicked.connect(self._perform_search)

        self.clear_button = QPushButton(QCoreApplication.translate("FolderLens", "Clear"))
        self.clear_button.clicked.connect(self._clear_search)

        self.toolbar = QToolBar(QCoreApplication.translate("FolderLens", "Main Toolbar"))
        self.addToolBar(self.toolbar)
        self.toolbar.addWidget(self.open_path_button)
        self.toolbar.addWidget(self.working_dir_input)

        self.language_label = QLabel(QCoreApplication.translate("FolderLens", "Language"))
        self.language_selector = QComboBox(self)
        self._load_translations()
        self.language_selector.currentTextChanged.connect(self._set_language)
        self.toolbar.addWidget(self.language_label)
        self.toolbar.addWidget(self.language_selector)

        button_layout.addWidget(self.search_input)
        button_layout.addWidget(self.search_button)
        button_layout.addWidget(self.clear_button)
        base_layout.addLayout(button_layout)

        main_widget = QWidget()
        main_widget.setLayout(base_layout)
        self.setCentralWidget(main_widget)

    def _load_translations(self):
        """Load available translation files."""
        package_dir = get_package_dir()
        qm_files = [f for f in os.listdir(package_dir) if f.endswith('.qm')]
        self.language_selector.addItems(qm_files if qm_files else ["English.qm"])

    def _open_path(self):
        """Open a directory selection dialog."""
        new_dir = QFileDialog.getExistingDirectory(
            self,
            QCoreApplication.translate("FolderLens", "Select Working Path"),
            self.working_dir
        )
        if new_dir:
            self.working_dir = new_dir
            self.model.setRootPath(self.working_dir)
            self.file_tree.setPath(self.working_dir)
            self.working_dir_input.setText(self.working_dir)

    def _change_working_dir(self):
        """Change working directory from input field."""
        new_path = self.working_dir_input.text()
        if os.path.isdir(new_path):
            self.working_dir = new_path
            self.model.setRootPath(self.working_dir)
            self.file_tree.setPath(self.working_dir)
        else:
            QMessageBox.warning(
                self,
                QCoreApplication.translate("FolderLens", "Invalid Path"),
                QCoreApplication.translate("FolderLens", "The entered path is invalid, please re-enter.")
            )

    def _perform_search(self):
        """Filter tree items by search query."""
        query = self.search_input.text().lower()
        iterator = QTreeWidgetItemIterator(self.file_tree)
        while iterator.value():
            item = iterator.value()
            matches = query in item.text(FileTreeWidget.COLUMN_NAME).lower()
            item.setHidden(not matches)
            iterator += 1

    def _clear_search(self):
        """Clear search and repopulate tree."""
        self.search_input.clear()
        self.file_tree.clear()
        self.file_tree.populate(self.working_dir)

    def _set_language(self):
        """Switch application language."""
        translation = self.language_selector.currentText()
        package_dir = get_package_dir()
        qm_path = os.path.join(package_dir, translation)
        self.translator.load(qm_path)
        QApplication.installTranslator(self.translator)
        self._retranslateUi()

    def _retranslateUi(self):
        """Update all UI text after language change."""
        self.setWindowTitle(
            QCoreApplication.translate("FolderLens", "FolderLens: A tool to show the details of folders, then sort and search.")
        )
        self.open_path_button.setText(QCoreApplication.translate("FolderLens", "Open Path"))
        self.search_input.setPlaceholderText(QCoreApplication.translate("FolderLens", "Enter file/folder name"))
        self.search_button.setText(QCoreApplication.translate("FolderLens", "Search"))
        self.clear_button.setText(QCoreApplication.translate("FolderLens", "Clear"))
        self.toolbar.setWindowTitle(QCoreApplication.translate("FolderLens", "Main Toolbar"))
        self.language_label.setText(QCoreApplication.translate("FolderLens", "Language"))
        self.file_tree.retranslateUi()


def main():
    """Application entry point."""
    app_module = sys.modules["__main__"].__package__
    if app_module:
        try:
            metadata = importlib.metadata.metadata(app_module)
            QApplication.setApplicationName(metadata.get("Formal-Name", "FolderLens"))
        except importlib.metadata.PackageNotFoundError:
            QApplication.setApplicationName("FolderLens")
    else:
        QApplication.setApplicationName("FolderLens")

    app = QApplication(sys.argv)
    main_window = FolderLens()
    main_window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()