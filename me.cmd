@echo off
where py >nul 2>nul && (py -3 "%~dp0me.py" %*) || (python "%~dp0me.py" %*)
