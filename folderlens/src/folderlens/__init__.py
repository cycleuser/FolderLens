"""FolderLens: A modern file and folder navigation, management and search tool."""

__version__ = "1.0.1"
__author__ = "Frederick"

from folderlens.app import main, FolderLens, FileTreeWidget, human_readable_size

__all__ = ["main", "FolderLens", "FileTreeWidget", "human_readable_size", "__version__", "__author__"]