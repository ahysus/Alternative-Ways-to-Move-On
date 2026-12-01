@echo off
rem Runs the benchmark: original D* Lite vs the improved versions, plus the other algorithms.
rem Results print here and are saved in the results folder. Takes a few minutes.
cd /d "%~dp0"
.venv\Scripts\python.exe src\benchmark.py %*
pause
