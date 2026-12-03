@echo off
chcp 65001 >nul
echo === Збірка Нагадувалки в .exe ===
python -m pip install --upgrade pip
python -m pip install PySide6 pyinstaller
python -m PyInstaller --noconsole --onefile --clean --name Nagaduvalka reminder_app.py
echo.
echo Готово! Файл: dist\Nagaduvalka.exe
pause
