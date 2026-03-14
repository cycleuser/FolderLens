# AGENTS.md

This document provides guidelines for AI coding agents working in the FolderLens repository.

## Project Overview

FolderLens is a Python GUI application for browsing, searching, and managing files and folders. Built with PySide6 (Qt for Python), it provides a tree-based file browser with features like async folder size calculation, search/filter, multi-language support, and context menu actions.

## Build, Run, and Test Commands

### Installation

```bash
# Install from PyPI (recommended)
pip install folderlens

# Install from source (editable mode)
pip install -e .

# Install with dev dependencies
pip install -e ".[dev]"

# Legacy: Install dependencies only
pip install -r requirements.txt
```

### Running the Application

```bash
# After pip install
folderlens

# Or as Python module
python -m folderlens

# Or run directly from source
python folderlens/src/folderlens/app.py
```

### Building for PyPI

```bash
# Build source distribution and wheel
python -m build

# Upload to PyPI
twine upload dist/*
```

### Building with Briefcase (Desktop App)

```bash
cd folderlens
briefcase create       # Create platform bundle
briefcase build        # Build the application
briefcase run          # Run the built application
briefcase package      # Package for distribution
```

### Testing

```bash
# Run all tests
pytest folderlens/tests/

# Run a single test file
pytest folderlens/tests/test_app.py

# Run a single test function
pytest folderlens/tests/test_app.py::test_first

# Run tests with verbose output
pytest folderlens/tests/ -v
```

### Linting and Type Checking

```bash
# Ruff for linting
ruff check folderlens/src/

# Type checking with mypy
mypy folderlens/src/folderlens/
```

## Code Style Guidelines

### Imports

Organize imports in the following order, separated by blank lines:

1. **Standard library imports** (alphabetically grouped)
2. **Third-party imports** (grouped by package, alphabetically within groups)
3. **Local imports** (last)

```python
# Standard library
import os
import sys
import time

# Third-party - Qt imports organized by module
from PySide6.QtCore import QCoreApplication, Signal, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QMainWindow, QWidget

# Local imports
from folderlens.submodule import SomeClass
```

### Naming Conventions

| Type | Convention | Example |
|------|------------|---------|
| Classes | PascalCase | `FolderLens`, `FileTreeWidget`, `SizeCalculator` |
| Functions/Methods | snake_case | `calculate_folder_size`, `human_readable_size` |
| Constants | UPPER_SNAKE_CASE | `COLUMN_NAME`, `COLUMN_SIZE` |
| Private methods | _leading_underscore | `_internal_helper` |
| Signals | snake_case | `size_computed` |
| Slot methods | snake_case | `on_item_expanded` |

### Code Formatting

- Use 4 spaces for indentation (no tabs)
- Maximum line length: 100 characters (flexible)
- Blank lines between class methods
- Two blank lines between top-level definitions

### Error Handling

Use try/except blocks with specific exception types:

```python
# Good: Specific exception handling
try:
    size = os.path.getsize(entry.path)
except OSError:
    pass

# For user-facing errors, use QMessageBox
try:
    os.remove(file_path)
except Exception as e:
    QMessageBox.warning(
        self,
        QCoreApplication.translate("FileTreeWidget", "Delete Error"),
        f"Failed to delete: {e}"
    )
```

### Qt-Specific Patterns

#### Signal/Slot Connections

```python
self.itemExpanded.connect(self.on_item_expanded)
self.search_button.clicked.connect(self.perform_search)
```

#### Translation Support

All user-visible strings must use `QCoreApplication.translate()`:

```python
QCoreApplication.translate("FileTreeWidget", "Name")
QCoreApplication.translate("FolderLens", "Open Path")
```

#### Thread Pool for Async Operations

```python
class SizeCalculator(QRunnable):
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.signals = SizeCalculatorSignals()

    def run(self):
        result = self._calculate_folder_size(self.path)
        self.signals.size_computed.emit(self.path, result)
```

### Documentation

- Use module-level docstrings with bilingual (Chinese/English) descriptions
- Use inline comments sparingly; prefer self-documenting code
- Function docstrings for complex methods

### File Organization

```
FolderLens/
├── pyproject.toml          # PyPI configuration
├── MANIFEST.in             # Package manifest
├── README.md               # Documentation
├── LICENSE
├── requirements.txt        # Legacy dependencies
├── folderlens/
│   ├── src/folderlens/
│   │   ├── __init__.py     # Package initialization
│   │   ├── __main__.py     # Entry point
│   │   ├── app.py          # Main application
│   │   ├── *.qm            # Translation binaries
│   │   └── *.ts            # Translation sources
│   └── tests/
│       └── test_app.py
└── dist/                   # Built packages
    ├── folderlens-*.tar.gz
    └── folderlens-*.whl
```

### Working with the Codebase

1. **Main entry point**: `folderlens/src/folderlens/__main__.py`
2. **Core application**: `folderlens/src/folderlens/app.py`
3. **Translation files**: `.ts` and `.qm` files in `folderlens/src/folderlens/`
4. **Dependencies**: Listed in `pyproject.toml`

### Testing Guidelines

- Place tests in `folderlens/tests/`
- Use pytest as the test framework
- Test file naming: `test_*.py`
- Test function naming: `test_*`

```python
def test_first():
    """An initial test for the app."""
    assert 1 + 1 == 2
```

## Dependencies

| Package | Purpose |
|---------|---------|
| PySide6 | Qt GUI framework (required) |
| pytest | Testing framework (dev) |
| build | Build packages (dev) |
| twine | Upload to PyPI (dev) |