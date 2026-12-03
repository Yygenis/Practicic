@echo off
echo === Building FM.exe ===
py -m pip install --upgrade pip
py -m pip install PySide6 pyinstaller
py -m PyInstaller --noconsole --onefile --clean --icon=app_icon.ico --add-data "app_icon.ico;." --name FM reminder_app.py
echo.
echo Done! File: dist\FM.exe
pause