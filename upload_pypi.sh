#!/bin/bash
echo "========================================"
echo "FolderLens PyPI Upload Script"
echo "========================================"
echo

# Clean old builds
echo "[1/3] Cleaning old builds..."
rm -rf build dist folderlens/src/folderlens.egg-info
echo "Done."
echo

# Build package
echo "[2/3] Building package..."
python -m build
if [ $? -ne 0 ]; then
    echo "Build failed!"
    exit 1
fi
echo "Done."
echo

# Upload to PyPI
echo "[3/3] Uploading to PyPI..."
twine upload dist/*
if [ $? -ne 0 ]; then
    echo "Upload failed!"
    exit 1
fi
echo "Done."
echo

echo "========================================"
echo "Successfully uploaded to PyPI!"
echo "========================================"