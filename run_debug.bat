@echo off
cd /d "%~dp0"
rem Ayni program, ama hata mesajlari bu pencerede gorunur.
".venv\Scripts\python.exe" main.py %*
pause
