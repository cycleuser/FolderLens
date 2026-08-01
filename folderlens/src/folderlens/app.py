"""
FolderLens: A modern file and folder navigation, management and search tool.
版本号：    1.0.1

FolderLens: 现代操作系统下基于语义检索思想实现的复合文件夹与文件遍历管理与快速检索工具
Version:     1.0.1
"""

import importlib.metadata
import platform
import subprocess
import sys
import time
import os
import shutil
from pathlib import Path

from PySide6.QtCore import (
    QCoreApplication, QObject, QRunnable, QThreadPool, Qt, QTranslator,
    Signal, QMimeData, QUrl
)
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QHeaderView, QLabel,
    QLineEdit, QMainWindow, QMenu, QMessageBox, QPushButton, QTreeWidget,
    QTreeWidgetItem, QTreeWidgetItemIterator, QToolBar, QVBoxLayout, QHBoxLayout,
    QWidget, QInputDialog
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


def reveal_in_explorer(path: str) -> None:
    """Reveal file/folder in system file manager (cross-platform)."""
    system = platform.system()
    if system == "Windows":
        subprocess.run(["explorer", "/select,", path])
    elif system == "Darwin":
        subprocess.run(["open", "-R", path])
    else:
        subprocess.run(["xdg-open", os.path.dirname(path)])


def get_file_info(path: str) -> dict:
    """Get detailed file information."""
    try:
        stat = os.stat(path)
        info = {
            "path": path,
            "name": os.path.basename(path),
            "size": stat.st_size if os.path.isfile(path) else 0,
            "created": time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(stat.st_ctime)),
            "modified": time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(stat.st_mtime)),
            "accessed": time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(stat.st_atime)),
            "is_dir": os.path.isdir(path),
            "is_file": os.path.isfile(path),
            "readable": os.access(path, os.R_OK),
            "writable": os.access(path, os.W_OK),
            "executable": os.access(path, os.X_OK),
        }
        if os.path.isfile(path):
            _, ext = os.path.splitext(path)
            info["extension"] = ext.lower()
        return info
    except OSError as e:
        return {"error": str(e)}


def human_readable_size(size: int | float, decimal_places: int = 2) -> str:
    """Convert bytes to human-readable format."""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB', 'PB']:
        if size < 1024.0:
            return f"{size:.{decimal_places}f} {unit}"
        size /= 1024.0
    return f"{size:.{decimal_places}f} PB"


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
        try:
            for root, dirs, files in os.walk(path):
                for f in files:
                    fp = os.path.join(root, f)
                    if os.path.exists(fp):
                        try:
                            total += os.path.getsize(fp)
                        except OSError:
                            pass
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
            my_size = self.data(3, Qt.ItemDataRole.UserRole) or 0
            other_size = other.data(3, Qt.ItemDataRole.UserRole) or 0
            return my_size < other_size
        return self.text(column).lower() < other.text(column).lower()


class FileTreeWidget(QTreeWidget):
    """Tree widget for displaying file system with comprehensive file operations."""

    COLUMN_NAME = 0
    COLUMN_TYPE = 1
    COLUMN_MODIFIED = 2
    COLUMN_SIZE = 3

    def __init__(self, parent=None):
        super().__init__(parent)
        self.working_dir = os.getcwd()
        self.clipboard_items = []
        self.cut_mode = False
        
        self.setColumnCount(4)
        self.setExpandsOnDoubleClick(False)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setSelectionMode(QTreeWidget.ExtendedSelection)
        
        self.itemExpanded.connect(self._on_item_expanded)
        self.setHeaderLabels([
            QCoreApplication.translate("FileTreeWidget", "Name"),
            QCoreApplication.translate("FileTreeWidget", "Type"),
            QCoreApplication.translate("FileTreeWidget", "Modified"),
            QCoreApplication.translate("FileTreeWidget", "Size")
        ])
        self.header().setSectionResizeMode(QHeaderView.Interactive)
        self.header().setStretchLastSection(True)
        self.setColumnWidth(0, 300)
        self.setColumnWidth(1, 80)
        self.setColumnWidth(2, 150)
        
        self.thread_pool = QThreadPool()
        self.size_cache = {}
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)
        self.setSortingEnabled(True)
        self.header().sectionClicked.connect(
            lambda column: self.sortByColumn(column, self.header().sortIndicatorOrder())
        )
        self.itemDoubleClicked.connect(self._on_double_click)
        
        self._setup_shortcuts()

    def _setup_shortcuts(self):
        """Setup keyboard shortcuts."""
        shortcuts = {
            "Ctrl+C": self._copy_items,
            "Ctrl+X": self._cut_items,
            "Ctrl+V": self._paste_items,
            "Delete": self._delete_selected,
            "F2": self._rename_item,
            "Ctrl+R": self._refresh,
            "Enter": self._open_selected,
            "Return": self._open_selected,
            "Ctrl+Shift+C": self._copy_path,
            "Backspace": self._go_up,
        }
        for key, action in shortcuts.items():
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.activated.connect(action)

    def populate(self, path: str | None = None, parent_item: QTreeWidgetItem | None = None):
        """Populate the tree with files and folders from the given path."""
        if path is None:
            path = self.working_dir
        try:
            entries = list(os.scandir(path))
            entries.sort(key=lambda e: (not e.is_dir(), e.name.lower()))
            
            for entry in entries:
                item = FileTreeWidgetItem()
                item.setText(self.COLUMN_NAME, entry.name)
                item.setText(self.COLUMN_TYPE, 
                    QCoreApplication.translate("FileTreeWidget", "Directory") if entry.is_dir() 
                    else QCoreApplication.translate("FileTreeWidget", "File"))
                item.setData(self.COLUMN_NAME, Qt.ItemDataRole.UserRole, entry.path)

                modified_time = time.strftime(
                    '%Y-%m-%d %H:%M:%S',
                    time.localtime(entry.stat().st_mtime)
                )
                item.setText(self.COLUMN_MODIFIED, modified_time)

                if entry.is_dir():
                    item.setText(self.COLUMN_SIZE, 
                        QCoreApplication.translate("FileTreeWidget", "Calculating..."))
                    item.setData(self.COLUMN_SIZE, Qt.ItemDataRole.UserRole, 0)
                    calculator = SizeCalculator(entry.path)
                    calculator.signals.size_computed.connect(self._update_folder_size)
                    self.thread_pool.start(calculator)
                    item.setExpanded(False)
                else:
                    try:
                        size = os.path.getsize(entry.path)
                        item.setText(self.COLUMN_SIZE, human_readable_size(size))
                        item.setData(self.COLUMN_SIZE, Qt.ItemDataRole.UserRole, size)
                    except OSError:
                        item.setText(self.COLUMN_SIZE, "-")
                        item.setData(self.COLUMN_SIZE, Qt.ItemDataRole.UserRole, 0)

                if parent_item:
                    parent_item.addChild(item)
                else:
                    self.addTopLevelItem(item)
        except PermissionError:
            QMessageBox.warning(
                self,
                QCoreApplication.translate("FileTreeWidget", "Permission Denied"),
                QCoreApplication.translate("FileTreeWidget", "Cannot access: {}").format(path)
            )
        except Exception as e:
            QMessageBox.warning(
                self,
                QCoreApplication.translate("FileTreeWidget", "Error"),
                str(e)
            )

    def _on_item_expanded(self, item: QTreeWidgetItem):
        """Lazy-load children when directory is expanded."""
        if not item.childCount():
            path = item.data(self.COLUMN_NAME, Qt.ItemDataRole.UserRole)
            if path and os.path.isdir(path):
                self.populate(path, parent_item=item)

    def _update_folder_size(self, path: str, size: int):
        """Update the folder size display after calculation."""
        iterator = QTreeWidgetItemIterator(self)
        while iterator.value():
            item = iterator.value()
            if item.data(self.COLUMN_NAME, Qt.ItemDataRole.UserRole) == path:
                item.setText(self.COLUMN_SIZE, human_readable_size(size))
                item.setData(self.COLUMN_SIZE, Qt.ItemDataRole.UserRole, size)
                break
            iterator += 1

    def setPath(self, new_path: str):
        """Set the root path and repopulate the tree."""
        self.working_dir = new_path
        self.clear()
        self.populate(new_path)

    def _get_selected_items(self) -> list:
        """Get list of selected items."""
        return self.selectedItems()

    def _get_selected_paths(self) -> list:
        """Get file paths of selected items."""
        return [item.data(self.COLUMN_NAME, Qt.ItemDataRole.UserRole) for item in self._get_selected_items()]

    def _show_context_menu(self, position):
        """Show comprehensive context menu for file operations."""
        items = self._get_selected_items()
        menu = QMenu(self)
        
        new_folder_action = None
        new_file_action = None
        
        if items:
            item = items[0]
            path = item.data(self.COLUMN_NAME, Qt.ItemDataRole.UserRole)
            is_dir = os.path.isdir(path)
            
            open_action = menu.addAction(
                QCoreApplication.translate("FileTreeWidget", "Open"))
            open_in_folder_action = menu.addAction(
                QCoreApplication.translate("FileTreeWidget", "Show in Explorer"))
            menu.addSeparator()
            
            cut_action = menu.addAction(
                QCoreApplication.translate("FileTreeWidget", "Cut"))
            copy_action = menu.addAction(
                QCoreApplication.translate("FileTreeWidget", "Copy"))
            copy_path_action = menu.addAction(
                QCoreApplication.translate("FileTreeWidget", "Copy Path"))
            copy_name_action = menu.addAction(
                QCoreApplication.translate("FileTreeWidget", "Copy Name"))
            menu.addSeparator()
            
            paste_action = menu.addAction(
                QCoreApplication.translate("FileTreeWidget", "Paste"))
            menu.addSeparator()
            
            rename_action = menu.addAction(
                QCoreApplication.translate("FileTreeWidget", "Rename"))
            delete_action = menu.addAction(
                QCoreApplication.translate("FileTreeWidget", "Delete"))
            menu.addSeparator()
            
            if is_dir:
                new_folder_action = menu.addAction(
                    QCoreApplication.translate("FileTreeWidget", "New Folder"))
                new_file_action = menu.addAction(
                    QCoreApplication.translate("FileTreeWidget", "New File"))
                menu.addSeparator()
            
            properties_action = menu.addAction(
                QCoreApplication.translate("FileTreeWidget", "Properties"))
            
            refresh_action = menu.addAction(
                QCoreApplication.translate("FileTreeWidget", "Refresh"))
            
            action = menu.exec(self.viewport().mapToGlobal(position))
            
            if action == open_action:
                self._open_selected()
            elif action == open_in_folder_action:
                self._reveal_in_explorer()
            elif action == cut_action:
                self._cut_items()
            elif action == copy_action:
                self._copy_items()
            elif action == copy_path_action:
                self._copy_path()
            elif action == copy_name_action:
                self._copy_name()
            elif action == paste_action:
                self._paste_items()
            elif action == rename_action:
                self._rename_item()
            elif action == delete_action:
                self._delete_selected()
            elif action == properties_action:
                self._show_properties()
            elif action == refresh_action:
                self._refresh()
            elif new_folder_action and action == new_folder_action:
                self._create_new_folder()
            elif new_file_action and action == new_file_action:
                self._create_new_file()
        else:
            refresh_action = menu.addAction(
                QCoreApplication.translate("FileTreeWidget", "Refresh"))
            new_folder_action = menu.addAction(
                QCoreApplication.translate("FileTreeWidget", "New Folder"))
            new_file_action = menu.addAction(
                QCoreApplication.translate("FileTreeWidget", "New File"))
            paste_action = menu.addAction(
                QCoreApplication.translate("FileTreeWidget", "Paste"))
            
            action = menu.exec(self.viewport().mapToGlobal(position))
            
            if action == refresh_action:
                self._refresh()
            elif action == paste_action:
                self._paste_items()
            elif action == new_folder_action:
                self._create_new_folder()
            elif action == new_file_action:
                self._create_new_file()

    def _on_double_click(self, item: QTreeWidgetItem, column: int):
        """Handle double-click on item."""
        self._open_item(item)

    def _open_selected(self):
        """Open all selected items."""
        for item in self._get_selected_items():
            self._open_item(item)

    def _open_item(self, item: QTreeWidgetItem):
        """Open a file or expand a directory."""
        file_path = item.data(self.COLUMN_NAME, Qt.ItemDataRole.UserRole)
        if not file_path:
            return
        if os.path.isdir(file_path):
            item.setExpanded(not item.isExpanded())
            if not item.childCount():
                self.populate(file_path, parent_item=item)
        elif os.path.isfile(file_path):
            open_file(file_path)

    def _reveal_in_explorer(self):
        """Reveal selected file in file explorer."""
        paths = self._get_selected_paths()
        for path in paths:
            reveal_in_explorer(path)

    def _copy_items(self):
        """Copy selected items to clipboard."""
        self.clipboard_items = self._get_selected_paths()
        self.cut_mode = False
        if self.clipboard_items:
            paths_text = "\n".join(self.clipboard_items)
            clipboard = QApplication.clipboard()
            mime_data = QMimeData()
            urls = [QUrl.fromLocalFile(p) for p in self.clipboard_items]
            mime_data.setUrls(urls)
            mime_data.setText(paths_text)
            clipboard.setMimeData(mime_data)

    def _cut_items(self):
        """Cut selected items to clipboard."""
        self.clipboard_items = self._get_selected_paths()
        self.cut_mode = True
        if self.clipboard_items:
            paths_text = "\n".join(self.clipboard_items)
            clipboard = QApplication.clipboard()
            mime_data = QMimeData()
            urls = [QUrl.fromLocalFile(p) for p in self.clipboard_items]
            mime_data.setUrls(urls)
            mime_data.setText(paths_text)
            clipboard.setMimeData(mime_data)

    def _paste_items(self):
        """Paste items from clipboard."""
        if not self.clipboard_items:
            clipboard = QApplication.clipboard()
            mime_data = clipboard.mimeData()
            if mime_data.hasUrls():
                self.clipboard_items = [url.toLocalFile() for url in mime_data.urls()]
            else:
                return
        
        target_dir = self._get_paste_target()
        if not target_dir:
            return
        
        for src_path in self.clipboard_items:
            if not os.path.exists(src_path):
                continue
            
            src_name = os.path.basename(src_path)
            dst_path = os.path.join(target_dir, src_name)
            
            if os.path.exists(dst_path):
                reply = QMessageBox.question(
                    self,
                    QCoreApplication.translate("FileTreeWidget", "File Exists"),
                    QCoreApplication.translate("FileTreeWidget", 
                        "'{}' already exists. Overwrite?").format(src_name),
                    QMessageBox.Yes | QMessageBox.No
                )
                if reply == QMessageBox.No:
                    continue
                try:
                    if os.path.isdir(dst_path):
                        shutil.rmtree(dst_path)
                    else:
                        os.remove(dst_path)
                except Exception as e:
                    QMessageBox.warning(self, 
                        QCoreApplication.translate("FileTreeWidget", "Error"),
                        str(e))
                    continue
            
            try:
                if self.cut_mode:
                    shutil.move(src_path, dst_path)
                else:
                    if os.path.isdir(src_path):
                        shutil.copytree(src_path, dst_path)
                    else:
                        shutil.copy2(src_path, dst_path)
            except Exception as e:
                QMessageBox.warning(self,
                    QCoreApplication.translate("FileTreeWidget", "Copy Error"),
                    QCoreApplication.translate("FileTreeWidget", 
                        "Failed to copy '{}': {}").format(src_name, e))
        
        if self.cut_mode:
            self.clipboard_items = []
            self.cut_mode = False
        
        self._refresh()

    def _get_paste_target(self) -> str | None:
        """Get the target directory for paste operation."""
        items = self._get_selected_items()
        if items:
            path = items[0].data(self.COLUMN_NAME, Qt.ItemDataRole.UserRole)
            if os.path.isdir(path):
                return path
            return os.path.dirname(path)
        return self.working_dir

    def _copy_path(self):
        """Copy file path to clipboard."""
        paths = self._get_selected_paths()
        if paths:
            clipboard = QApplication.clipboard()
            clipboard.setText("\n".join(paths))

    def _copy_name(self):
        """Copy file name to clipboard."""
        names = [os.path.basename(p) for p in self._get_selected_paths()]
        if names:
            clipboard = QApplication.clipboard()
            clipboard.setText("\n".join(names))

    def _rename_item(self):
        """Rename selected item."""
        items = self._get_selected_items()
        if len(items) != 1:
            return
        
        item = items[0]
        old_path = item.data(self.COLUMN_NAME, Qt.ItemDataRole.UserRole)
        old_name = os.path.basename(old_path)
        
        new_name, ok = QInputDialog.getText(
            self,
            QCoreApplication.translate("FileTreeWidget", "Rename"),
            QCoreApplication.translate("FileTreeWidget", "New name:"),
            QLineEdit.Normal,
            old_name
        )
        
        if ok and new_name and new_name != old_name:
            parent_dir = os.path.dirname(old_path)
            new_path = os.path.join(parent_dir, new_name)
            
            if os.path.exists(new_path):
                QMessageBox.warning(self,
                    QCoreApplication.translate("FileTreeWidget", "Error"),
                    QCoreApplication.translate("FileTreeWidget", "Name already exists."))
                return
            
            try:
                os.rename(old_path, new_path)
                item.setText(self.COLUMN_NAME, new_name)
                item.setData(self.COLUMN_NAME, Qt.ItemDataRole.UserRole, new_path)
            except Exception as e:
                QMessageBox.warning(self,
                    QCoreApplication.translate("FileTreeWidget", "Rename Error"),
                    str(e))

    def _delete_selected(self):
        """Delete selected items."""
        items = self._get_selected_items()
        if not items:
            return
        
        paths = self._get_selected_paths()
        count = len(paths)
        
        message = QCoreApplication.translate("FileTreeWidget", 
            "Are you sure you want to delete {} item(s)?\n\n{}").format(
                count, "\n".join(paths[:5]) + ("..." if count > 5 else ""))
        
        confirm = QMessageBox.question(
            self,
            QCoreApplication.translate("FileTreeWidget", "Delete Confirmation"),
            message,
            QMessageBox.Yes | QMessageBox.No
        )
        
        if confirm == QMessageBox.Yes:
            deleted_items = []
            for item, path in zip(items, paths):
                try:
                    if os.path.isdir(path):
                        shutil.rmtree(path)
                    else:
                        os.remove(path)
                    deleted_items.append(item)
                except Exception as e:
                    QMessageBox.warning(self,
                        QCoreApplication.translate("FileTreeWidget", "Delete Error"),
                        QCoreApplication.translate("FileTreeWidget", 
                            "Failed to delete '{}': {}").format(os.path.basename(path), e))
            
            for item in deleted_items:
                parent = item.parent()
                if parent:
                    parent.removeChild(item)
                else:
                    index = self.indexOfTopLevelItem(item)
                    self.takeTopLevelItem(index)

    def _show_properties(self):
        """Show properties dialog for selected item."""
        items = self._get_selected_items()
        if len(items) != 1:
            return
        
        item = items[0]
        path = item.data(self.COLUMN_NAME, Qt.ItemDataRole.UserRole)
        info = get_file_info(path)
        
        if "error" in info:
            QMessageBox.warning(self,
                QCoreApplication.translate("FileTreeWidget", "Error"),
                info["error"])
            return
        
        type_str = QCoreApplication.translate("FileTreeWidget", "Directory") if info["is_dir"] \
            else QCoreApplication.translate("FileTreeWidget", "File")
        
        props = f"""{QCoreApplication.translate("FileTreeWidget", "Properties")}

{QCoreApplication.translate("FileTreeWidget", "Name")}: {info["name"]}
{QCoreApplication.translate("FileTreeWidget", "Type")}: {type_str}
{QCoreApplication.translate("FileTreeWidget", "Path")}: {info["path"]}
{QCoreApplication.translate("FileTreeWidget", "Size")}: {human_readable_size(info["size"])}
{QCoreApplication.translate("FileTreeWidget", "Created")}: {info["created"]}
{QCoreApplication.translate("FileTreeWidget", "Modified")}: {info["modified"]}
{QCoreApplication.translate("FileTreeWidget", "Accessed")}: {info["accessed"]}

{QCoreApplication.translate("FileTreeWidget", "Permissions")}:
  {'R' if info['readable'] else '-'}{'W' if info['writable'] else '-'}{'X' if info['executable'] else '-'}
"""
        QMessageBox.information(self,
            QCoreApplication.translate("FileTreeWidget", "Properties"),
            props)

    def _create_new_folder(self):
        """Create a new folder."""
        target_dir = self._get_paste_target()
        if not target_dir:
            return
        
        name, ok = QInputDialog.getText(
            self,
            QCoreApplication.translate("FileTreeWidget", "New Folder"),
            QCoreApplication.translate("FileTreeWidget", "Folder name:")
        )
        
        if ok and name:
            new_path = os.path.join(target_dir, name)
            try:
                os.makedirs(new_path, exist_ok=False)
                self._refresh()
            except FileExistsError:
                QMessageBox.warning(self,
                    QCoreApplication.translate("FileTreeWidget", "Error"),
                    QCoreApplication.translate("FileTreeWidget", "Folder already exists."))
            except Exception as e:
                QMessageBox.warning(self,
                    QCoreApplication.translate("FileTreeWidget", "Error"),
                    str(e))

    def _create_new_file(self):
        """Create a new file."""
        target_dir = self._get_paste_target()
        if not target_dir:
            return
        
        name, ok = QInputDialog.getText(
            self,
            QCoreApplication.translate("FileTreeWidget", "New File"),
            QCoreApplication.translate("FileTreeWidget", "File name:")
        )
        
        if ok and name:
            new_path = os.path.join(target_dir, name)
            try:
                Path(new_path).touch(exist_ok=False)
                self._refresh()
            except FileExistsError:
                QMessageBox.warning(self,
                    QCoreApplication.translate("FileTreeWidget", "Error"),
                    QCoreApplication.translate("FileTreeWidget", "File already exists."))
            except Exception as e:
                QMessageBox.warning(self,
                    QCoreApplication.translate("FileTreeWidget", "Error"),
                    str(e))

    def _refresh(self):
        """Refresh the current view."""
        current_item = self.currentItem()
        if current_item:
            parent = current_item.parent()
            if parent:
                parent_path = parent.data(self.COLUMN_NAME, Qt.ItemDataRole.UserRole)
                parent.takeChildren()
                self.populate(parent_path, parent_item=parent)
                return
        self.clear()
        self.populate(self.working_dir)

    def _go_up(self):
        """Navigate to parent directory."""
        parent = os.path.dirname(self.working_dir)
        if parent and parent != self.working_dir:
            self.setPath(parent)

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
            QCoreApplication.translate("FolderLens", 
                "FolderLens - File Browser & Manager")
        )
        self.setGeometry(100, 100, 1000, 700)
        
        self.statusBar().showMessage(
            QCoreApplication.translate("FolderLens", "Ready"))

        base_layout = QVBoxLayout()
        button_layout = QHBoxLayout()

        self.working_dir_input = QLineEdit(self.working_dir)
        self.working_dir_input.returnPressed.connect(self._change_working_dir)

        self.file_tree = FileTreeWidget()
        self.file_tree.setItemsExpandable(True)

        base_layout.addWidget(self.file_tree)

        self.open_path_button = QPushButton(
            QCoreApplication.translate("FolderLens", "Open Path"))
        self.open_path_button.clicked.connect(self._open_path)

        self.up_button = QPushButton(
            QCoreApplication.translate("FolderLens", "Up"))
        self.up_button.clicked.connect(self._go_up)

        self.refresh_button = QPushButton(
            QCoreApplication.translate("FolderLens", "Refresh"))
        self.refresh_button.clicked.connect(self._refresh)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(
            QCoreApplication.translate("FolderLens", "Enter file/folder name"))
        self.search_input.textChanged.connect(self._perform_search)

        self.search_button = QPushButton(
            QCoreApplication.translate("FolderLens", "Search"))
        self.search_button.clicked.connect(self._perform_search)

        self.clear_button = QPushButton(
            QCoreApplication.translate("FolderLens", "Clear"))
        self.clear_button.clicked.connect(self._clear_search)

        self.toolbar = QToolBar(
            QCoreApplication.translate("FolderLens", "Main Toolbar"))
        self.addToolBar(self.toolbar)
        self.toolbar.addWidget(self.open_path_button)
        self.toolbar.addWidget(self.up_button)
        self.toolbar.addWidget(self.refresh_button)
        self.toolbar.addWidget(self.working_dir_input)

        self.language_label = QLabel(
            QCoreApplication.translate("FolderLens", "Language"))
        self.language_selector = QComboBox(self)
        self._load_translations()
        self.language_selector.currentIndexChanged.connect(self._set_language)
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
        qm_files = sorted(f for f in os.listdir(package_dir) if f.endswith('.qm'))
        if not qm_files:
            return
        for qm_file in qm_files:
            display_name = os.path.splitext(qm_file)[0]
            self.language_selector.addItem(display_name, qm_file)

    def _open_path(self):
        """Open a directory selection dialog."""
        new_dir = QFileDialog.getExistingDirectory(
            self,
            QCoreApplication.translate("FolderLens", "Select Working Path"),
            self.working_dir
        )
        if new_dir:
            self.working_dir = new_dir
            self.file_tree.setPath(self.working_dir)
            self.working_dir_input.setText(self.working_dir)
            self.statusBar().showMessage(
                QCoreApplication.translate("FolderLens", "Current: {}").format(self.working_dir))

    def _change_working_dir(self):
        """Change working directory from input field."""
        new_path = self.working_dir_input.text()
        if os.path.isdir(new_path):
            self.working_dir = new_path
            self.file_tree.setPath(self.working_dir)
            self.statusBar().showMessage(
                QCoreApplication.translate("FolderLens", "Current: {}").format(self.working_dir))
        else:
            QMessageBox.warning(
                self,
                QCoreApplication.translate("FolderLens", "Invalid Path"),
                QCoreApplication.translate("FolderLens", 
                    "The entered path is invalid, please re-enter.")
            )

    def _go_up(self):
        """Navigate to parent directory."""
        self.file_tree._go_up()
        self.working_dir = self.file_tree.working_dir
        self.working_dir_input.setText(self.working_dir)

    def _refresh(self):
        """Refresh the file tree."""
        self.file_tree._refresh()

    def _perform_search(self):
        """Filter tree items by search query."""
        query = self.search_input.text().lower()
        iterator = QTreeWidgetItemIterator(self.file_tree)
        visible_count = 0
        while iterator.value():
            item = iterator.value()
            matches = query in item.text(FileTreeWidget.COLUMN_NAME).lower()
            item.setHidden(not matches)
            if matches:
                visible_count += 1
            iterator += 1
        self.statusBar().showMessage(
            QCoreApplication.translate("FolderLens", 
                "Found {} item(s)").format(visible_count))

    def _clear_search(self):
        """Clear search and repopulate tree."""
        self.search_input.clear()
        self.file_tree.clear()
        self.file_tree.populate(self.working_dir)

    def _set_language(self):
        """Switch application language."""
        qm_file = self.language_selector.currentData()
        if not qm_file:
            return
        package_dir = get_package_dir()
        qm_path = os.path.join(package_dir, qm_file)
        QApplication.removeTranslator(self.translator)
        self.translator = QTranslator(self)
        if self.translator.load(qm_path):
            QApplication.installTranslator(self.translator)
        self._retranslateUi()

    def _retranslateUi(self):
        """Update all UI text after language change."""
        self.setWindowTitle(
            QCoreApplication.translate("FolderLens", 
                "FolderLens - File Browser & Manager")
        )
        self.open_path_button.setText(
            QCoreApplication.translate("FolderLens", "Open Path"))
        self.up_button.setText(
            QCoreApplication.translate("FolderLens", "Up"))
        self.refresh_button.setText(
            QCoreApplication.translate("FolderLens", "Refresh"))
        self.search_input.setPlaceholderText(
            QCoreApplication.translate("FolderLens", "Enter file/folder name"))
        self.search_button.setText(
            QCoreApplication.translate("FolderLens", "Search"))
        self.clear_button.setText(
            QCoreApplication.translate("FolderLens", "Clear"))
        self.toolbar.setWindowTitle(
            QCoreApplication.translate("FolderLens", "Main Toolbar"))
        self.language_label.setText(
            QCoreApplication.translate("FolderLens", "Language"))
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

    QApplication.setApplicationVersion("    1.0.1")
    
    app = QApplication(sys.argv)
    main_window = FolderLens()
    main_window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()