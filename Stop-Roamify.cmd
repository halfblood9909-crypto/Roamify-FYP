@echo off
"%~dp0.venv\Scripts\python.exe" "%~dp0scripts\local_app.py" stop
if errorlevel 1 pause
