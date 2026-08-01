"""Comprehensive tests for FolderLens app module."""

import os
import tempfile
from pathlib import Path

import pytest

from PySide6.QtCore import Qt

from folderlens.app import (
    get_file_info,
    get_package_dir,
    open_file,
    reveal_in_explorer,
    human_readable_size,
    FileTreeWidget,
    FileTreeWidgetItem,
    SizeCalculator,
    SizeCalculatorSignals,
)


class TestGetPackageDir:
    """Tests for get_package_dir."""

    def test_returns_string(self):
        result = get_package_dir()
        assert isinstance(result, str)

    def test_returns_existing_directory(self):
        result = get_package_dir()
        assert os.path.isdir(result)

    def test_contains_app_py(self):
        result = get_package_dir()
        assert os.path.isfile(os.path.join(result, "app.py"))


class TestGetFileInfo:
    """Tests for get_file_info."""

    def test_regular_file(self):
        with tempfile.NamedTemporaryFile(delete=False, suffix=".txt") as f:
            f.write(b"hello world")
            f.flush()
            path = f.name
        try:
            info = get_file_info(path)
            assert info["name"] == os.path.basename(path)
            assert info["path"] == path
            assert info["size"] == 11
            assert info["is_file"] is True
            assert info["is_dir"] is False
            assert info["extension"] == ".txt"
            assert info["created"]
            assert info["modified"]
            assert info["accessed"]
            assert "error" not in info
        finally:
            os.unlink(path)

    def test_directory(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            info = get_file_info(tmpdir)
            assert info["is_dir"] is True
            assert info["is_file"] is False
            assert "extension" not in info
            assert "error" not in info

    def test_nonexistent_path(self):
        info = get_file_info("/nonexistent/path/file.txt")
        assert "error" in info

    def test_readable_and_writable(self):
        with tempfile.NamedTemporaryFile(delete=False) as f:
            path = f.name
        try:
            info = get_file_info(path)
            assert info["readable"] is True
            assert info["writable"] is True
        finally:
            os.unlink(path)


class TestSizeCalculator:
    """Tests for SizeCalculator."""

    def test_empty_directory(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            calc = SizeCalculator(tmpdir)
            result = calc._calculate_folder_size(tmpdir)
            assert result == 0

    def test_single_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = os.path.join(tmpdir, "test.txt")
            with open(filepath, "w") as f:
                f.write("a" * 1024)
            calc = SizeCalculator(tmpdir)
            result = calc._calculate_folder_size(tmpdir)
            assert result == 1024

    def test_nested_directories(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            os.makedirs(os.path.join(tmpdir, "sub1", "sub2"))
            with open(os.path.join(tmpdir, "f1.txt"), "w") as f:
                f.write("a" * 100)
            with open(os.path.join(tmpdir, "sub1", "f2.txt"), "w") as f:
                f.write("b" * 200)
            with open(os.path.join(tmpdir, "sub1", "sub2", "f3.txt"), "w") as f:
                f.write("c" * 300)
            calc = SizeCalculator(tmpdir)
            result = calc._calculate_folder_size(tmpdir)
            assert result == 600

    def test_nonexistent_path(self):
        calc = SizeCalculator("/nonexistent/path")
        result = calc._calculate_folder_size("/nonexistent/path")
        assert result == 0

    def test_signals_exist(self):
        calc = SizeCalculator("/tmp")
        assert hasattr(calc, "signals")
        assert isinstance(calc.signals, SizeCalculatorSignals)
        assert hasattr(calc.signals, "size_computed")


class TestHumanReadableSize:
    """Tests for human_readable_size standalone function."""

    def test_zero(self):
        assert human_readable_size(0) == "0.00 B"

    def test_bytes(self):
        assert human_readable_size(1) == "1.00 B"
        assert human_readable_size(500) == "500.00 B"
        assert human_readable_size(1023) == "1023.00 B"

    def test_kilobytes(self):
        assert human_readable_size(1024) == "1.00 KB"
        assert human_readable_size(1536) == "1.50 KB"
        assert human_readable_size(1024 * 10) == "10.00 KB"

    def test_megabytes(self):
        assert human_readable_size(1024 * 1024) == "1.00 MB"

    def test_gigabytes(self):
        assert human_readable_size(1024 ** 3) == "1.00 GB"

    def test_terabytes(self):
        assert human_readable_size(1024 ** 4) == "1.00 TB"

    def test_petabytes(self):
        assert human_readable_size(1024 ** 5) == "1.00 PB"
        assert "PB" in human_readable_size(1024 ** 6)

    def test_negative_size(self):
        assert human_readable_size(-1) == "-1.00 B"

    def test_custom_decimal_places(self):
        assert human_readable_size(1024, decimal_places=0) == "1 KB"
        assert human_readable_size(1536, decimal_places=1) == "1.5 KB"
        assert human_readable_size(1536, decimal_places=3) == "1.500 KB"

    def test_float_input(self):
        assert human_readable_size(1.5) == "1.50 B"
        assert human_readable_size(1050.0) == "1.03 KB"


class TestFileTreeWidgetItem:
    """Tests for FileTreeWidgetItem."""

    def test_create_item_no_app(self):
        """FileTreeWidgetItem can be created without QApplication."""
        item = FileTreeWidgetItem()
        assert item is not None


class TestPackageStructure:
    """Tests for package metadata and structure."""

    def test_version_is_string(self):
        import folderlens
        assert isinstance(folderlens.__version__, str)

    def test_version_format(self):
        import folderlens
        parts = folderlens.__version__.split(".")
        assert len(parts) == 3

    def test_author_is_string(self):
        import folderlens
        assert isinstance(folderlens.__author__, str)

    def test_main_is_callable(self):
        from folderlens.app import main
        assert callable(main)

    def test_folderlens_class_exists(self):
        from folderlens.app import FolderLens
        assert FolderLens is not None

    def test_file_tree_widget_class_exists(self):
        from folderlens.app import FileTreeWidget
        assert FileTreeWidget is not None


class TestAppModuleFunctionality:
    """Functional tests requiring a QApplication."""

    @pytest.fixture(scope="class")
    def qapp(self):
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance()
        if app is None:
            app = QApplication([])
        yield app

    @pytest.fixture
    def working_dir(self):
        tmpdir = tempfile.mkdtemp()
        yield tmpdir
        import shutil
        shutil.rmtree(tmpdir, ignore_errors=True)

    @pytest.fixture
    def tree(self, qapp, working_dir):
        old_cwd = os.getcwd()
        os.chdir(working_dir)
        widget = FileTreeWidget()
        yield widget
        os.chdir(old_cwd)

    def test_initial_state(self, tree):
        assert tree.working_dir is not None
        assert tree.clipboard_items == []
        assert tree.cut_mode is False
        assert tree.columnCount() == 4

    def test_populate_creates_items(self, tree, working_dir):
        os.makedirs(os.path.join(working_dir, "dir1"))
        with open(os.path.join(working_dir, "file1.txt"), "w") as f:
            f.write("test")
        tree.populate(working_dir)
        assert tree.topLevelItemCount() == 2

    def test_populate_sorts_dirs_first(self, tree, working_dir):
        os.makedirs(os.path.join(working_dir, "zdir"))
        with open(os.path.join(working_dir, "afile.txt"), "w") as f:
            f.write("test")
        tree.populate(working_dir)
        first_item = tree.topLevelItem(0)
        assert first_item is not None
        path = first_item.data(FileTreeWidget.COLUMN_NAME, Qt.ItemDataRole.UserRole)
        assert os.path.isdir(path)

    def test_populate_empty_directory(self, tree, working_dir):
        tree.populate(working_dir)
        assert tree.topLevelItemCount() == 0

    def test_get_selected_paths_empty(self, tree):
        assert tree._get_selected_paths() == []

    def test_setPath_updates_working_dir(self, tree, working_dir):
        tree.setPath(working_dir)
        assert tree.working_dir == working_dir

    def test_column_constants(self, tree):
        assert FileTreeWidget.COLUMN_NAME == 0
        assert FileTreeWidget.COLUMN_TYPE == 1
        assert FileTreeWidget.COLUMN_MODIFIED == 2
        assert FileTreeWidget.COLUMN_SIZE == 3

    def test_get_paste_target_defaults_to_working_dir(self, tree):
        assert tree._get_paste_target() == tree.working_dir

    def test_get_paste_target_from_selected_directory(self, tree, working_dir):
        subdir = os.path.join(working_dir, "sub")
        os.makedirs(subdir)
        tree.populate(working_dir)
        for i in range(tree.topLevelItemCount()):
            item = tree.topLevelItem(i)
            if item.data(tree.COLUMN_NAME, Qt.ItemDataRole.UserRole) == subdir:
                item.setSelected(True)
                break
        target = tree._get_paste_target()
        assert os.path.realpath(target) == os.path.realpath(subdir)

    def test_populate_file_has_readable_size(self, tree, working_dir):
        with open(os.path.join(working_dir, "file.txt"), "w") as f:
            f.write("hello")
        tree.populate(working_dir)
        size_text = tree.topLevelItem(0).text(tree.COLUMN_SIZE)
        assert "B" in size_text or "KB" in size_text
