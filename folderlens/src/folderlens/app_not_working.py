"""
FolderLens: A tool to show the details of folders and sort them.
"""


import importlib.metadata
import sys
import imghdr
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
    QTextBrowser, QTextEdit, QWidget, QToolBar, QFileDialog, QTableView,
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
    size_computed = Signal(str, int)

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
                        pass  # 忽略无法访问的文件
        return total

class CustomFileSystemModel(QFileSystemModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.size_cache = {}
        self.thread_pool = QThreadPool()

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole):
        if not index.isValid():
            return None

        if role == Qt.DisplayRole:
            if index.column() == self.sizeColumn():  # Size column
                file_path = self.filePath(index)
                if self.isDir(index):
                    if file_path in self.size_cache:
                        size = self.size_cache[file_path]
                        return self.human_readable_size(size)
                    else:
                        # 启动异步计算
                        calculator = SizeCalculator(file_path)
                        calculator.signals.size_computed.connect(self.update_size)
                        self.thread_pool.start(calculator)
                        return "Calculating..."
                else:
                    size = super().data(index, role)
                    return size
        return super().data(index, role)

    def update_size(self, path, size):
        self.size_cache[path] = size
        index = self.index(path)
        if index.isValid():
            # 更新 Size 列
            size_index = index.sibling(index.row(), self.sizeColumn())
            self.dataChanged.emit(size_index, size_index)

    def human_readable_size(self, size, decimal_places=2):
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024.0:
                return f"{size:.{decimal_places}f} {unit}"
            size /= 1024.0
        return f"{size:.{decimal_places}f} PB"

    def sizeColumn(self):
        return 1  # 默认 Size 列索引为1

class FileTree(QTreeView):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSortingEnabled(True)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self.open_context_menu)

        # 使用自定义的模型
        self.model = CustomFileSystemModel()
        self.model.setRootPath(os.getcwd())
        self.setModel(self.model)
        self.setRootIndex(self.model.index(os.getcwd()))

        # 确保表头可见
        self.header().setVisible(True)

        # 设置列宽（QFileSystemModel 默认有4列）
        self.setColumnWidth(0, 250)  # Name
        self.setColumnWidth(1, 100)  # Size
        self.setColumnWidth(2, 150)  # Type
        self.setColumnWidth(3, 200)  # Date Modified

        # 设置表头的调整模式
        for i in range(4):
            self.header().setSectionResizeMode(i, QHeaderView.Interactive)

    def open_context_menu(self, position):
        menu = QMenu(self)
        open_action = menu.addAction("打开")
        delete_action = menu.addAction("删除")
        action = menu.exec(self.viewport().mapToGlobal(position))
        index = self.indexAt(position)
        if action == open_action:
            self.open_item(index)
        elif action == delete_action:
            self.delete_item(index)

    def open_item(self, index):
        if not index.isValid():
            return
        file_path = self.model.filePath(index)
        if os.path.isdir(file_path):
            self.setRootIndex(index)
        else:
            os.startfile(file_path)  # Windows 上打开文件

    def delete_item(self, index):
        if not index.isValid():
            return
        file_path = self.model.filePath(index)
        confirm = QMessageBox.question(self, "删除确认", f"确定要删除 '{file_path}' 吗？")
        if confirm == QMessageBox.Yes:
            try:
                if os.path.isdir(file_path):
                    os.rmdir(file_path)
                else:
                    os.remove(file_path)
                self.model.remove(index)
            except Exception as e:
                QMessageBox.warning(self, "删除失败", f"无法删除 '{file_path}': {e}")



class FolderLens(QMainWindow):
    def __init__(self):
        super().__init__()
        self.working_dir = current_directory
        # Flag to track if GatherIMG has been executed
        self.gather_executed = False
        # Initialize UI
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("FolderLens: A tool to show the details of folders and sort them.")
        self.setGeometry(100, 100, 800, 600)

        self.base_layout = QVBoxLayout()
        self.button_layout = QHBoxLayout()
        self.working_dir_label = QLabel("Working Directory: " + self.working_dir)

        # Set up the file system model
        self.model = QFileSystemModel()
        self.model.setRootPath(self.working_dir)
        self.model.setFilter(QDir.NoDotAndDotDot | QDir.AllDirs | QDir.Files)

        # Set up the tree view for file management
        # self.file_tree = QTreeView()
        self.file_tree = FileTree()
        self.file_tree.setModel(self.model)
        self.file_tree.setRootIndex(self.model.index(self.working_dir))
        self.file_tree.setSortingEnabled(True)
        self.file_tree.setSelectionMode(QAbstractItemView.SingleSelection)
        # self.file_tree.setColumnWidth(0, 250)  # Set width for the first column (Name)
        # self.file_tree.hideColumn(1)  # Hide Size column
        # self.file_tree.hideColumn(2)  # Hide Type column
        # self.file_tree.hideColumn(3)  # Hide Date column

        self.base_layout.addWidget(self.working_dir_label)
        self.base_layout.addWidget(self.file_tree)

        # Create buttons
        self.change_dir_button = QPushButton("Change Working Directory")
        self.change_dir_button.clicked.connect(self.change_working_directory)
        self.gather_button = QPushButton("Gather Photos by Date")
        self.gather_button.clicked.connect(self.GatherIMG)
        self.rename_button = QPushButton("Rename Photos by Date")
        self.rename_button.clicked.connect(self.RenameIMG)

        # Add "Classify by File Type" button
        self.classify_button = QPushButton("Classify by File Type")
        self.classify_button.clicked.connect(self.ClassifyByFileType)

        # Add buttons to layout
        self.button_layout.addWidget(self.change_dir_button)
        # self.button_layout.addWidget(self.classify_button)  # Add new button to layout
        # self.button_layout.addWidget(self.gather_button)
        # self.button_layout.addWidget(self.rename_button)
        self.base_layout.addLayout(self.button_layout)

        # Set main widget
        self.main_widget = QWidget()
        self.main_widget.setLayout(self.base_layout)
        self.setCentralWidget(self.main_widget)

        self.show()

    def change_working_directory(self):
        new_dir = QFileDialog.getExistingDirectory(self, "Select Working Directory")
        if new_dir:
            self.working_dir = new_dir
            self.working_dir_label.setText("Working Directory: " + self.working_dir)
            self.model.setRootPath(self.working_dir)
            self.file_tree.setRootIndex(self.model.index(self.working_dir))
            # Reset the gather_executed flag if directory changes
            self.gather_executed = False
            self.gather_button.setEnabled(True)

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

    def GatherIMG(self):
        """
        Traverse all subdirectories to gather images and organize them into date-based folders.
        Prevents multiple executions to avoid recursive moves.
        """
        if self.gather_executed:
            QMessageBox.warning(self, "Operation Not Allowed", "Gather Photos by Date has already been executed.")
            return

        try:
            # Define a regex pattern that matches both IMG_ and VID_ prefixes
            pattern = r'^(IMG|VID)_(\d{8})_?.*'  # Matches IMG_20241108_XXXX and VID_20241108_XXXX

            for root, dirs, files in os.walk(self.working_dir):
                # Skip date directories to prevent recursive processing
                if self.is_date_directory(os.path.basename(root)):
                    continue

                for file in files:
                    match = re.match(pattern, file)
                    if match:
                        prefix, date = match.groups()
                        date_dir = os.path.join(root, date)

                        # Create the date directory if it doesn't exist
                        if not os.path.exists(date_dir):
                            os.makedirs(date_dir)
                            print(f"Created directory: {date_dir}")

                        src_file = os.path.join(root, file)
                        dst_file = os.path.join(date_dir, file)

                        # Move the file if it's not already in the target directory
                        if src_file != dst_file:
                            shutil.move(src_file, dst_file)
                            print(f"Moved {src_file} to {dst_file}")

            # Refresh the model to reflect changes
            self.refresh_model()
            print("GatherIMG completed successfully.")
            QMessageBox.information(self, "Operation Completed", "Gather Photos by Date completed successfully.")
            # Disable the gather button to prevent re-execution
            self.gather_button.setEnabled(False)
            self.gather_executed = True

        except Exception as e:
            print(f"Error in GatherIMG: {e}")
            QMessageBox.critical(self, "Error", f"An error occurred in GatherIMG: {e}")

    def RenameIMG(self):
        """
        Traverse all subdirectories to rename date-based directories into a readable format.
        """
        try:
            for root, dirs, _ in os.walk(self.working_dir, topdown=False):
                for dir_name in dirs:
                    if self.is_date_directory(dir_name):
                        old_dir_path = os.path.join(root, dir_name)
                        new_dir_name = self.format_date_directory(dir_name)
                        new_dir_path = os.path.join(root, new_dir_name)

                        # Prevent renaming if the new directory name already exists
                        if not os.path.exists(new_dir_path):
                            os.rename(old_dir_path, new_dir_path)
                            print(f"Renamed {old_dir_path} to {new_dir_path}")
                        else:
                            print(f"Directory {new_dir_path} already exists. Skipping rename.")

            # Refresh the model to reflect changes
            self.refresh_model()
            print("RenameIMG completed successfully.")
            QMessageBox.information(self, "Operation Completed", "Rename Photos by Date completed successfully.")

        except Exception as e:
            print(f"Error in RenameIMG: {e}")
            QMessageBox.critical(self, "Error", f"An error occurred in RenameIMG: {e}")

    def refresh_model(self):
        """
        Refresh the QFileSystemModel to update the QTreeView.
        """
        self.model.setRootPath('')  # Reset the root path
        self.model.setRootPath(self.working_dir)  # Reassign the root path to trigger refresh

    def is_date_directory(self, dir_name):
        """
        Check if a directory name matches the YYYYMMDD format.
        """
        return re.fullmatch(r'\d{8}', dir_name) is not None

    def format_date_directory(self, dir_name):
        """
        Convert a directory name from 'YYYYMMDD' to 'YYYY年MM月DD日'.
        """
        try:
            date_obj = datetime.strptime(dir_name, '%Y%m%d')
            return date_obj.strftime('%Y年%m月%d日')
        except ValueError:
            # If the directory name is not a valid date, return it unchanged
            return dir_name


def main():
    # Linux desktop environments use an app's .desktop file to integrate the app
    # into their application menus. The .desktop file of this app will include
    # the StartupWMClass key, set to app's formal name. This helps associate the
    # app's windows to its menu item.
    #
    # For association to work, any windows of the app must have WMCLASS property
    # set to match the value set in app's desktop file. For PySide6, this is set
    # with setApplicationName().

    # Find the name of the module that was used to start the app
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