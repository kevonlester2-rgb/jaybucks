@echo off
cd /d "%~dp0"
title Making PradaDS4Windows.exe
where python >nul 2>nul
if errorlevel 1 (
  echo Python not found. Installing it with winget...
  winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
  echo.
  echo Python installed. CLOSE this window and double-click "Make EXE.bat" again.
  pause
  exit /b
)
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto fail
python -m PyInstaller --noconfirm --clean --noconsole --onefile --name PradaDS4Windows --add-data "assets;assets" --collect-all vgamepad --collect-all pygame --hidden-import pygame._sdl2.controller app.py
if errorlevel 1 goto fail
copy /y "dist\PradaDS4Windows.exe" "%USERPROFILE%\Desktop\PradaDS4Windows.exe"
echo.
echo DONE. PradaDS4Windows.exe is on your Desktop.
echo If a ViGEmBus installer appeared earlier, finish it and restart Windows once.
pause
exit /b
:fail
echo.
echo Something failed - take a photo or copy the text above and send it to me.
pause
