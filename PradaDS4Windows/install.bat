@echo off
cd /d "%~dp0"
echo Installing Prada DS4Windows requirements...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
echo.
echo If a "ViGEmBus" installer window opened: accept it, finish it, and restart Windows if asked.
echo Then double-click run.bat
pause
