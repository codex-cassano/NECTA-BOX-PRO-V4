@echo off
REM ============================================================
REM  NECTA BOX PRO V4.0 - Build Windows .exe with PyInstaller
REM  Double-click this file, or run it from Command Prompt.
REM ============================================================
cd /d "%~dp0"

echo [1/3] Checking PyInstaller...
python -m PyInstaller --version >nul 2>&1
if errorlevel 1 (
    echo Installing PyInstaller...
    python -m pip install --upgrade pyinstaller
)

echo [2/3] Building NECTA_BOX_PRO_V4.exe (this can take a few minutes)...
python -m PyInstaller --noconfirm --clean --onedir --windowed ^
    --name "NECTA_BOX_PRO_V4" ^
    --icon "practice_covers\app_icon.ico" ^
    --add-data "practice_covers;practice_covers" ^
    --add-data "settings.json;." ^
    --add-data "cloud_config.json;." ^
    --hidden-import cloud_sync ^
    --collect-all ttkbootstrap ^
    --collect-all plyer ^
    --hidden-import vlc ^
    main.py

if errorlevel 1 (
    echo.
    echo BUILD FAILED. Read the error above.
    pause
    exit /b 1
)

echo [3/3] Done! Your app is in:
echo     dist\NECTA_BOX_PRO_V4\NECTA_BOX_PRO_V4.exe
echo Copy the WHOLE folder "dist\NECTA_BOX_PRO_V4" to where you want.
echo Note: VLC (64-bit) must be installed on the PC that runs the app.
pause
