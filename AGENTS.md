# AGENTS.md

Guidelines for AI coding agents working in the FolderLens repository.

## Project Overview

FolderLens is a Python GUI application for browsing, searching, and managing files and folders. Built with PySide6 (Qt for Python), it provides a tree-based file browser with async folder size calculation, search/filter, multi-language support, and context menu actions.

## Build, Run, and Test Commands

```bash
# Install (editable mode with dev dependencies)
pip install -e ".[dev]"

# Run the application
folderlens
# Or: python -m folderlens

# Run all tests
pytest folderlens/tests/

# Run a single test file
pytest folderlens/tests/test_app.py

# Run a single test function
pytest folderlens/tests/test_app.py::test_first

# Run tests with verbose output
pytest folderlens/tests/ -v

# Linting
ruff check folderlens/src/

# Type checking
mypy folderlens/src/folderlens/

# Build for PyPI
python -m build
```

## Code Style Guidelines

### Imports

Organize imports in order: standard library, third-party, local. Separate groups with blank lines.

```python
import os
import sys
from pathlib import Path

from PySide6.QtCore import QCoreApplication, Signal, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QMainWindow

from folderlens.submodule import SomeClass
```

### Naming Conventions

| Type | Convention | Example |
|------|------------|---------|
| Classes | PascalCase | `FolderLens`, `FileTreeWidget`, `SizeCalculator` |
| Functions/Methods | snake_case | `calculate_folder_size`, `get_file_info` |
| Constants | UPPER_SNAKE_CASE | `COLUMN_NAME`, `COLUMN_SIZE` |
| Private methods | _leading_underscore | `_on_item_expanded`, `_get_paste_target` |
| Signals | snake_case | `size_computed` |
| Slot handlers | snake_case with `on_` prefix | `on_item_expanded` |

### Type Hints

Use Python 3.10+ union syntax (`str | None` instead of `Optional[str]`). Add type hints to function parameters and return values:

```python
def _human_readable_size(self, size: int | float, decimal_places: int = 2) -> str:
def populate(self, path: str | None = None, parent_item: QTreeWidgetItem | None = None):
def _get_selected_paths(self) -> list:
```

### Code Formatting

- 4 spaces for indentation (no tabs)
- Maximum line length: ~100 characters (flexible)
- Blank line between class methods
- Two blank lines between top-level definitions
- Minimal inline comments; prefer self-documenting code

### Error Handling

Use specific exception types. For user-facing errors, use `QMessageBox`:

```python
# Silent handling for file operations
try:
    size = os.path.getsize(entry.path)
except OSError:
    pass

# User-facing errors
try:
    os.remove(file_path)
except Exception as e:
    QMessageBox.warning(
        self,
        QCoreApplication.translate("FileTreeWidget", "Error"),
        str(e)
    )
```

### Qt-Specific Patterns

**Signal/Slot Connections:**
```python
self.itemExpanded.connect(self._on_item_expanded)
self.search_button.clicked.connect(self._perform_search)
```

**Translation Support** (required for all user-visible strings):
```python
QCoreApplication.translate("FileTreeWidget", "Name")
QCoreApplication.translate("FolderLens", "Open Path")
```

**Async Operations with QThreadPool:**
```python
class SizeCalculator(QRunnable):
    def __init__(self, path: str):
        super().__init__()
        self.path = path
        self.signals = SizeCalculatorSignals()

    def run(self):
        result = self._calculate_folder_size(self.path)
        self.signals.size_computed.emit(self.path, result)
```

### Documentation

- Module-level docstrings: bilingual (Chinese/English) preferred
- Class docstrings: one-line description
- Method docstrings: for complex methods only

```python
"""
FolderLens: A modern file and folder navigation tool.
版本号：1.0.0
"""

class SizeCalculator(QRunnable):
    """Background task to calculate folder size."""

def _calculate_folder_size(self, path: str) -> int:
    """Recursively calculate folder size in bytes."""
```

## File Organization

```
folderlens/
├── src/folderlens/
│   ├── __init__.py      # Package exports
│   ├── __main__.py      # Entry point (calls main())
│   ├── app.py           # Main application code
│   └── *.qm, *.ts       # Translation files
└── tests/
    └── test_app.py
```

## Key Classes

| Class | File | Purpose |
|-------|------|---------|
| `FolderLens` | app.py | Main QMainWindow application |
| `FileTreeWidget` | app.py | Tree widget with file operations |
| `FileTreeWidgetItem` | app.py | Custom item with size sorting |
| `SizeCalculator` | app.py | Background folder size calculator |

## Testing Guidelines

- Place tests in `folderlens/tests/`
- Use pytest framework
- Test file naming: `test_*.py`
- Test function naming: `test_*`

## Dependencies

| Package | Purpose |
|---------|---------|
| PySide6 | Qt GUI framework (required) |
| pytest | Testing framework (dev) |
| build | Build packages (dev) |
| twine | Upload to PyPI (dev) |