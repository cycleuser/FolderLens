"""
FolderLens: A tool to show the details of folders and sort them.
"""


import importlib.metadata
import sys
import time
import base64
import tempfile
import json
import pickle
import shutil
import sqlite3
import re
import os
import numpy as np
import itertools
import math
import ollama
import mistune
import chardet

import matplotlib.cm as cm
import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.path import Path
from matplotlib.patches import ConnectionStyle, Polygon
from matplotlib.collections import PatchCollection
from matplotlib import collections

try:
    from importlib import metadata as importlib_metadata
except ImportError:
    # Backwards compatibility - importlib.metadata was added in Python 3.8
    import importlib_metadata

from datetime import datetime
from PySide6.QtGui import QAction, QFont, QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QComboBox, QAbstractItemView, QHBoxLayout, QHeaderView, QLabel, QTreeView,
    QListWidgetItem, QMainWindow, QApplication, QMenu, QSizePolicy,
    QTextBrowser, QTextEdit, QTreeWidgetItemIterator, QWidget, QToolBar, QFileDialog, QTableView,
    QVBoxLayout, QHBoxLayout, QWidget, QSlider, QGroupBox, QLabel,
    QWidgetAction, QPushButton, QSizePolicy, QMessageBox, QFileSystemModel, QTreeWidget, QTreeWidgetItem, QMenu
)
from PySide6.QtCore import (
    QAbstractTableModel, QModelIndex, QObject, QRunnable, QSize, QThreadPool, QVariantAnimation, Qt, QTranslator, QLocale, QLibraryInfo, QDir, Signal
)
from PySide6.QtWebEngineWidgets import QWebEngineView

from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
import pandas as pd
from PySide6.QtGui import QGuiApplication

from PySide6.QtCore import QAbstractTableModel, Qt, QModelIndex

from scipy.stats import gmean

plt.rcParams['font.family'] = 'serif'
plt.rcParams['font.serif'] = ['Times New Roman'] + plt.rcParams['font.serif']
plt.rcParams['svg.fonttype'] = 'none'
plt.rcParams['pdf.fonttype'] = 'truetype'

# 获取当前文件的绝对路径
current_file_path = os.path.abspath(__file__)

# 获取当前文件的目录
current_directory = os.path.dirname(current_file_path)
working_directory = os.path.dirname(current_file_path)
# 改变当前工作目录
os.chdir(current_directory)


class SizeCalculatorSignals(QObject):
    size_computed = Signal(str, object)  # Change int to object to handle large sizes

class SizeCalculator(QRunnable):
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.signals = SizeCalculatorSignals()

    def run(self):
        total_size = self.calculate_folder_size(self.path)
        self.signals.size_computed.emit(self.path, total_size)

    def calculate_folder_size(self, path):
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
    def __lt__(self, other):
        if not isinstance(other, FileTreeWidgetItem):
            return super().__lt__(other)
        column = self.treeWidget().sortColumn()
        # For the "Size" column, compare using the numeric value
        if column == 3:
            my_size = self.data(3, Qt.UserRole) or 0
            other_size = other.data(3, Qt.UserRole) or 0
            return my_size < other_size
        # For other columns, do a simple text comparison
        return self.text(column).lower() < other.text(column).lower()

class FileTreeWidget(QTreeWidget):
    # Define column indices
    COLUMN_NAME = 0
    COLUMN_TYPE = 1
    COLUMN_MODIFIED = 2
    COLUMN_SIZE = 3
    COLUMN_FOLDER_SIZE = 4
    COLUMN_SORT_SIZE = 5

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setColumnCount(4)
        self.setHeaderLabels(["Name", "Type", "Modified", "Size"])
        self.header().setSectionResizeMode(QHeaderView.Interactive)
        self.thread_pool = QThreadPool()
        self.size_cache = {}
        self.populate()
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self.open_context_menu)
        self.setSortingEnabled(True)
        self.header().sectionClicked.connect(
            lambda column: self.sortByColumn(column, self.header().sortIndicatorOrder())
        )

    def populate(self, path=os.getcwd(), parent_item=None):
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
                    # Show placeholder text for folders; size is computed asynchronously
                    item.setText(self.COLUMN_SIZE, "Calculating...")
                    item.setData(self.COLUMN_SIZE, Qt.UserRole, 0)
                    calculator = SizeCalculator(entry.path)
                    calculator.signals.size_computed.connect(self.update_folder_size)
                    self.thread_pool.start(calculator)
                else:
                    # For files, compute size immediately
                    size = os.path.getsize(entry.path)
                    item.setText(self.COLUMN_SIZE, self.human_readable_size(size))
                    item.setData(self.COLUMN_SIZE, Qt.UserRole, size)

                if parent_item:
                    parent_item.addChild(item)
                else:
                    self.addTopLevelItem(item)
        except PermissionError:
            pass

    def update_folder_size(self, path, size):
        iterator = QTreeWidgetItemIterator(self)
        while iterator.value():
            item = iterator.value()
            if item.text(self.COLUMN_NAME) == os.path.basename(path):
                item.setText(self.COLUMN_SIZE, self.human_readable_size(size))
                item.setData(self.COLUMN_SIZE, Qt.UserRole, size)
                break
            iterator += 1

    def human_readable_size(self, size, decimal_places=2):
        for unit in ['B', 'KB', 'MB', 'GB', 'TB', 'PB']:
            if size < 1024.0:
                return f"{size:.{decimal_places}f} {unit}"
            size /= 1024.0
        return f"{size:.{decimal_places}f} PB"

    def sortByColumn(self, column, order):
        super().sortByColumn(column, order)

    def setPath(self, new_path):
        self.path = new_path
        self.clear()
        self.populate(new_path)


    # def convert_size_to_bytes(self,size_str):
    #     size_str = size_str.strip().upper()
    #     try:
    #         if size_str.endswith('GB'):
    #             return float(size_str[:-2]) * 1024 ** 3
    #         elif size_str.endswith('MB'):
    #             return float(size_str[:-2]) * 1024 ** 2
    #         elif size_str.endswith('KB'):
    #             return float(size_str[:-2]) * 1024
    #         elif size_str.endswith('B'):
    #             return float(size_str[:-1])
    #         else:
    #             return float(size_str)
    #     except ValueError:
    #         return 0
        
    def convert_size_to_bytes(self, size_str):
        import re
        units = {"B": 1, "KB": 1024, "MB": 1024 ** 2, "GB": 1024 ** 3, "TB": 1024 ** 4}
        size_str = size_str.strip()
        match = re.match(r'([\d\.]+)\s*([KMGT]?B)', size_str, re.IGNORECASE)
        if match:
            number, unit = match.groups()
            number = float(number)
            unit = unit.upper()
            multiplier = units.get(unit, 1)
            return number * multiplier
        else:
            return 0

    def open_context_menu(self, position):
        item = self.itemAt(position)
        if item:
            menu = QMenu(self)
            open_action = menu.addAction("Open")
            delete_action = menu.addAction("Delete")
            action = menu.exec(self.viewport().mapToGlobal(position))
            if action == open_action:
                self.open_item(item)
            elif action == delete_action:
                self.delete_item(item)

    def open_item(self, item):
        file_path = item.data(self.COLUMN_NAME, Qt.UserRole)
        print(f"Opening {file_path}")
        if item.text(self.COLUMN_TYPE) == "Directory":
            item.setExpanded(not item.isExpanded())
            if item.childCount() == 0:
                self.populate(file_path, parent_item=item)
        else:
            os.startfile(file_path)

    def delete_item(self, item):
        file_path = os.path.join(os.getcwd(), item.text(0))
        confirm = QMessageBox.question(self, "Delete Confirmation", f"Sure to Delete '{file_path}' ?")
        if confirm == QMessageBox.Yes:
            try:
                if item.text(1) == "Directory":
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
                QMessageBox.warning(self, "Delete Error", f"Fail to Delete '{file_path}': {e}")

class FolderLens(QMainWindow):
    def __init__(self):
        super().__init__()
        self.working_dir = current_directory
        # Initialize UI
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("FolderLens: A tool to show the details of folders and sort them.")
        self.setGeometry(100, 100, 800, 600)

        self.base_layout = QVBoxLayout()
        self.button_layout = QHBoxLayout()
        self.working_dir_label = QLabel("Working Path: " + self.working_dir)

        # Set up the file system model
        self.model = QFileSystemModel()
        self.model.setRootPath(self.working_dir)
        self.model.setFilter(QDir.NoDotAndDotDot | QDir.AllDirs | QDir.Files)

        self.file_tree =  FileTreeWidget()

        self.base_layout.addWidget(self.working_dir_label)
        self.base_layout.addWidget(self.file_tree)

        # Create buttons
        self.open_path_button = QPushButton("Open Path")
        self.open_path_button.clicked.connect(self.open_path)

        # Add buttons to layout
        # self.button_layout.addWidget(self.open_path_button)
        # self.base_layout.addLayout(self.button_layout)

        self.toolbar = QToolBar("Main Toolbar")
        self.addToolBar(self.toolbar)
        self.toolbar.addWidget(self.open_path_button)

        # Set main widget
        self.main_widget = QWidget()
        self.main_widget.setLayout(self.base_layout)
        self.setCentralWidget(self.main_widget)

        self.show()

    def open_path(self):
        new_dir = QFileDialog.getExistingDirectory(self, "Select Working Path")
        if new_dir:
            self.working_dir = new_dir
            self.working_dir_label.setText("Working Path: " + self.working_dir)
            self.model.setRootPath(self.working_dir)
            # self.file_tree.setRootIndex(self.model.index(self.working_dir))
            self.file_tree.setPath(self.working_dir) 
            os.chdir(self.working_dir)

    def ClassifyByFileType(self):
        """
        Classify files by their type (e.g., mp4, jpg) and move them into corresponding subfolders.
        """
        try:
            # List all items in the working directory
            for file in os.listdir(self.working_dir):
                file_path = os.path.join(self.working_dir, file)
                # Check if it's a file
                if os.path.isfile(file_path):
                    _, ext = os.path.splitext(file)
                    ext = ext.lower().strip('.')
                    if ext == '':
                        ext = 'no_extension'
                    ext_dir = os.path.join(self.working_dir, ext)
                    # Create the extension directory if it doesn't exist
                    if not os.path.exists(ext_dir):
                        os.makedirs(ext_dir)
                        print(f"Created directory: {ext_dir}")
                    dst_file = os.path.join(ext_dir, file)
                    # Move the file if it's not already in the target directory
                    if file_path != dst_file:
                        shutil.move(file_path, dst_file)
                        print(f"Moved {file_path} to {dst_file}")
            # Refresh the model to reflect changes
            self.refresh_model()
            print("ClassifyByFileType completed successfully.")
            QMessageBox.information(self, "Operation Completed", "Classify by File Type completed successfully.")
        except Exception as e:
            print(f"Error classifying files: {e}")
            QMessageBox.critical(self, "Error", f"An error occurred in ClassifyByFileType: {e}")

def main():
    app_module = sys.modules["__main__"].__package__
    # Retrieve the app's metadata
    metadata = importlib.metadata.metadata(app_module)

    QApplication.setApplicationName(metadata["Formal-Name"])

    app = QApplication(sys.argv)
    main_window = FolderLens()
    sys.exit(app.exec())



if __name__ == '__main__':
    app = QApplication(sys.argv)
    main_window = FolderLens()
    main_window.show()  # 显示主窗口
    sys.exit(app.exec())