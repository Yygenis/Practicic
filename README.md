# FM

A lightweight Windows desktop reminder and task-scheduling application built with Python, PySide6, and SQLite.

## Features
- **Quick Entry (`Alt+Space`)**: Add tasks instantly with a global hotkey (`Ctrl+Alt+N` fallback if `Alt+Space` is taken).
- **Radial Snooze Menu**: Hold and drag on the timer button to snooze reminders, or drag to the outer gray zone to cancel.
- **Weekly Calendar (Drag & Drop)**: Visually manage tasks and drag them between days to reschedule.
- **Custom iOS-Style Time Picker**: Smooth scrollable wheel for choosing hours and minutes.
- **Smart Background Autostart**: Launches silently in the system tray on Windows startup (`--autostart`) and only pops up due reminders without interrupting your workflow.
- **Persistent Storage**: Tasks and settings are stored locally in `%APPDATA%\Nagaduvalka`.

## Installation (Windows)
1. Go to the **Releases** section of this repository.
2. Download **`FMSetup.exe`**.
3. Run the installer and follow the setup wizard. No Python installation required.

## Running from Source
If you want to run or modify the code directly:
```bash
py -m pip install PySide6
py reminder_app.py
