@echo off
rem Builds dist\LaTeXBuilder\LaTeXBuilder.exe. Needs Python 3.10 or later (python.org) with "Add python.exe to PATH" ticked.
rem Usage from cmd:  build_exe.bat           (installs or updates wxPython, PyInstaller and accessible-output2 first)
rem                  build_exe.bat nopip     (skips that step, for example without internet)
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install Python 3.10 or later from python.org and tick "Add python.exe to PATH".
  goto fail
)
if /i not "%~1"=="nopip" (
  python -m pip install --upgrade pip
  python -m pip install --upgrade wxPython pyinstaller accessible-output2
  if errorlevel 1 (
    echo Installing the Python packages failed. Check the internet connection, or run: build_exe.bat nopip
    goto fail
  )
)
python -m PyInstaller --noconfirm --clean --windowed --name LaTeXBuilder --collect-all accessible_output2 --add-data "latexBuilder\manual;latexBuilder\manual" --add-data "latexBuilder\version.txt;latexBuilder" app.py
if errorlevel 1 (
  echo PyInstaller reported an error. Read the lines above.
  goto fail
)
if not exist "dist\LaTeXBuilder\LaTeXBuilder.exe" (
  echo dist\LaTeXBuilder\LaTeXBuilder.exe was not made. Read the lines above.
  goto fail
)
echo.
echo Done. The program is in dist\LaTeXBuilder\LaTeXBuilder.exe
echo Next: build_nsis.bat makes the installer (or build_all.bat does both steps).
echo Optional: copy nvdaControllerClient64.dll (from NV Access) next to LaTeXBuilder.exe so confirmations are spoken by NVDA.
if not defined LB_NOPAUSE pause
exit /b 0
:fail
if not defined LB_NOPAUSE pause
exit /b 1
