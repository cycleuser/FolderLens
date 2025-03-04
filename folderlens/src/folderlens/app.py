"""
FolderLens :现代操作系统下基于语义检索思想实现的复合文件夹与文件遍历管理与快速检索工具
版本号：1.0.0
FolderLens: A tool to show the details of folders, then sort and search.
version:1.0.0
"""


import importlib.metadata
import sys
import threading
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
    QComboBox, QAbstractItemView, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QTreeView,
    QListWidgetItem, QMainWindow, QApplication, QMenu, QSizePolicy,
    QTextBrowser, QTextEdit, QTreeWidgetItemIterator, QWidget, QToolBar, QFileDialog, QTableView,
    QVBoxLayout, QHBoxLayout, QWidget, QSlider, QGroupBox, QLabel,
    QWidgetAction, QPushButton, QSizePolicy, QMessageBox, QFileSystemModel, QTreeWidget, QTreeWidgetItem, QMenu
)
from PySide6.QtCore import (
    QAbstractTableModel, QCoreApplication, QModelIndex, QObject, QRunnable, QSize, QThreadPool, QVariantAnimation, Qt, QTranslator, QLocale, QLibraryInfo, QDir, Signal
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
        self.setExpandsOnDoubleClick(False)
        self.itemExpanded.connect(self.on_item_expanded)
        self.setHeaderLabels([
            QCoreApplication.translate("FileTreeWidget", "Name"),
            QCoreApplication.translate("FileTreeWidget", "Type"),
            QCoreApplication.translate("FileTreeWidget", "Modified"),
            QCoreApplication.translate("FileTreeWidget", "Size")
        ])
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
                    item.setText(self.COLUMN_SIZE, QCoreApplication.translate("FileTreeWidget","Loading..."))
                    item.setData(self.COLUMN_SIZE, Qt.UserRole, 0)
                    calculator = SizeCalculator(entry.path)
                    calculator.signals.size_computed.connect(self.update_folder_size)
                    self.thread_pool.start(calculator)
                    # 默认折叠
                    item.setExpanded(False)
                else:
                    # For files, compute size immediately
                    try:
                        size = os.path.getsize(entry.path)
                        item.setText(self.COLUMN_SIZE, self.human_readable_size(size))
                        item.setData(self.COLUMN_SIZE, Qt.UserRole, size)
                    except:
                        pass

                if parent_item:
                    parent_item.addChild(item)
                else:
                    self.addTopLevelItem(item)
        except PermissionError:
            pass
    def on_item_expanded(self, item):
        # Lazy-load children when directory is expanded
        if item.childCount() == 1 and item.child(0).text(0) == QCoreApplication.translate("Loading..."):
            item.takeChild(0)
            path = item.data(self.COLUMN_NAME, Qt.UserRole)
            self.populate(path, parent_item=item, recursive=False)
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
            open_action = menu.addAction(QCoreApplication.translate("FileTreeWidget", "Open"))
            delete_action = menu.addAction(QCoreApplication.translate("FileTreeWidget", "Delete"))
            action = menu.exec(self.viewport().mapToGlobal(position))
            if action == open_action:
                self.open_item(item)
            elif action == delete_action:
                self.delete_item(item)

    def open_item(self, item):
        file_path = item.data(self.COLUMN_NAME, Qt.UserRole)
        print(QCoreApplication.translate("FileTreeWidget", "Opening ") + file_path)
        if item.text(self.COLUMN_TYPE) == QCoreApplication.translate("FileTreeWidget", "Directory"):
            item.setExpanded(not item.isExpanded())
            if item.childCount() == 0:
                self.populate(file_path, parent_item=item)
        else:
            os.startfile(file_path)

    def delete_item(self, item):
        file_path = os.path.join(os.getcwd(), item.text(0))
        confirm = QMessageBox.question(
            self,
            QCoreApplication.translate("FileTreeWidget", "Delete Confirmation"),
            QCoreApplication.translate("FileTreeWidget", "Sure to Delete '{}' ?").format(file_path)
        )
        if confirm == QMessageBox.Yes:
            try:
                if item.text(1) == QCoreApplication.translate("FileTreeWidget", "Directory"):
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
        self.setHeaderLabels([
            QCoreApplication.translate("FileTreeWidget", "Name"),
            QCoreApplication.translate("FileTreeWidget", "Type"),
            QCoreApplication.translate("FileTreeWidget", "Modified"),
            QCoreApplication.translate("FileTreeWidget", "Size")
        ])

class FolderLens(QMainWindow):
    def __init__(self):
        super().__init__()
        self.working_dir = current_directory
        # Initialize UI
        
        self.translator = QTranslator(self)
        self.init_ui()
        # self.setLanguage()

    def init_ui(self):
        self.setWindowTitle(QCoreApplication.translate("FolderLens", "FolderLens: A tool to show the details of folders, then sort and search."))
        self.setGeometry(100, 100, 800, 600)

        self.base_layout = QVBoxLayout()
        self.button_layout = QHBoxLayout()
        self.working_dir_input = QLineEdit(self.working_dir)
        self.working_dir_input.returnPressed.connect(self.change_working_dir)

        # Set up the file system model
        self.model = QFileSystemModel()
        self.model.setRootPath(self.working_dir)
        self.model.setFilter(QDir.NoDotAndDotDot | QDir.AllDirs | QDir.Files)

        self.file_tree =  FileTreeWidget()
        self.file_tree.setItemsExpandable(True)  # 使左侧可折叠

        # self.base_layout.addWidget(self.working_dir_input)
        self.base_layout.addWidget(self.file_tree)

        # Create buttons
        self.open_path_button = QPushButton(QCoreApplication.translate("FolderLens", "Open Path"))
        self.open_path_button.clicked.connect(self.open_path)
        
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(QCoreApplication.translate("FolderLens", "Enter file/folder name"))
        self.search_input.returnPressed.connect(self.perform_search)  # 回车搜索

        self.search_button = QPushButton(QCoreApplication.translate("FolderLens", "Search"))
        self.search_button.clicked.connect(self.perform_search)

        self.clear_button = QPushButton(QCoreApplication.translate("FolderLens", "Clear"))
        self.clear_button.clicked.connect(self.clear_search)

        self.toolbar = QToolBar(QCoreApplication.translate("FolderLens", "Main Toolbar"))
        self.addToolBar(self.toolbar)
        self.toolbar.addWidget(self.open_path_button)
        self.toolbar.addWidget(self.working_dir_input)
        
        self.language_label = QLabel(QCoreApplication.translate("FolderLens", "Language"))
        self.language_selector = QComboBox(self)     
        self.qm_files = [file for file in os.listdir()  if file.endswith('.qm')]
        # print(self.qm_files)
        self.language_selector.addItems(self.qm_files)
        self.language_selector.currentTextChanged.connect(self.setLanguage)
        self.toolbar.addWidget(self.language_label)
        self.toolbar.addWidget(self.language_selector)    

        
        # Add buttons to layout
        self.button_layout.addWidget(self.search_input)
        self.button_layout.addWidget(self.search_button)
        self.button_layout.addWidget(self.clear_button)
        self.base_layout.addLayout(self.button_layout)

        # Set main widget
        self.main_widget = QWidget()
        self.main_widget.setLayout(self.base_layout)
        self.setCentralWidget(self.main_widget)
        self.show()

    def open_path(self):
        new_dir = QFileDialog.getExistingDirectory(self, QCoreApplication.translate("FolderLens", "Select Working Path"), self.working_dir)
        if new_dir:
            # QMessageBox.information(self, QCoreApplication.translate("FolderLens", "Path Valid"), QCoreApplication.translate("FolderLens", "Switched to the new path."))
            self.working_dir = new_dir
            self.model.setRootPath(self.working_dir)
            self.file_tree.setPath(self.working_dir)
            os.chdir(self.working_dir)
        else:
            # QMessageBox.warning(self, QCoreApplication.translate("FolderLens", "Invalid Path"), QCoreApplication.translate("FolderLens", "The entered path is invalid, please re-enter."))
            pass
    def retranslateUi(self):
        # 更新窗口标题
        self.setWindowTitle(QCoreApplication.translate("FolderLens", "FolderLens: A tool to show the details of folders, then sort and search."))
        # 更新工具栏文本
        self.open_path_button.setText(QCoreApplication.translate("FolderLens", "Open Path"))
        self.search_input.setPlaceholderText(QCoreApplication.translate("FolderLens", "Enter file/folder name"))
        self.search_button.setText(QCoreApplication.translate("FolderLens", "Search"))
        self.clear_button.setText(QCoreApplication.translate("FolderLens", "Clear"))
        self.toolbar.setWindowTitle(QCoreApplication.translate("FolderLens", "Main Toolbar"))
        self.language_label.setText(QCoreApplication.translate("FolderLens", "Language"))
        
        # 调用 FileTreeWidget 的 retranslateUi 方法
        self.file_tree.retranslateUi()

    def setLanguage(self):                
        # 加载.qm文件
        self.translation = self.language_selector.currentText()
        print(self.translation)
        self.translator.load(self.translation)
        QApplication.installTranslator(self.translator)
        self.retranslateUi()

    def change_working_dir(self):
        new_path = self.working_dir_input.text()
        if os.path.isdir(new_path):
            self.working_dir = new_path
            self.model.setRootPath(self.working_dir)
            self.file_tree.setPath(self.working_dir)
            os.chdir(self.working_dir)
        else:
            # QMessageBox.warning(self, QCoreApplication.translate("Invalid Path"), QCoreApplication.translate("The path does not exist."))
            pass
    
    def perform_search(self):
        query = self.search_input.text().lower()
        def matches_filter(item):
            return query in item.text(FileTreeWidget.COLUMN_NAME).lower()
        iterator = QTreeWidgetItemIterator(self.file_tree)
        while iterator.value():
            item = iterator.value()
            item.setHidden(not matches_filter(item))
            iterator += 1

    def clear_search(self):
        self.search_input.clear()
        self.file_tree.clear()
        self.file_tree.populate(self.working_dir)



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