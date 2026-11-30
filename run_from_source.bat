@echo off
rem Starts LaTeX Builder without building an exe. Needs Python 3.10 or later with wxPython (python -m pip install wxPython accessible-output2).
rem A .tex file name can follow it. Works from any folder, also from a shortcut.
python "%~dp0app.py" %*
if errorlevel 1 pause
