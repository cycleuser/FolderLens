@echo off
echo ========================================
echo FolderLens PyPI Upload Script
echo ========================================
echo.

REM Clean old builds
echo [1/3] Cleaning old builds...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist folderlens\src\folderlens.egg-info rmdir /s /q folderlens\src\folderlens.egg-info
echo Done.
echo.

REM Build package
echo [2/3] Building package...
python -m build
if %errorlevel% neq 0 (
    echo Build failed!
    pause
    exit /b 1
)
echo Done.
echo.

REM Upload to PyPI
echo [3/3] Uploading to PyPI...
twine upload dist/*
if %errorlevel% neq 0 (
    echo Upload failed!
    pause
    exit /b 1
)
echo Done.
echo.

echo ========================================
echo Successfully uploaded to PyPI!
echo ========================================
pause