@echo off
rem Makes installer_output\LaTeXBuilder-Setup-<version>.exe with NSIS from dist\LaTeXBuilder.
rem Run build_exe.bat first (or build_all.bat for both). NSIS 3 is free: https://nsis.sourceforge.io
rem Usage from cmd:  build_nsis.bat            (the version number in latexBuilder\version.txt)
rem                  build_nsis.bat 2.7.0      (another version number, this time only)
cd /d "%~dp0"
set VER=%~1
if "%VER%"=="" set /p VER=<"latexBuilder\version.txt"
if not exist "dist\LaTeXBuilder\LaTeXBuilder.exe" (
  echo dist\LaTeXBuilder\LaTeXBuilder.exe was not found. Run build_exe.bat first.
  goto fail
)
set MAKENSIS=
for %%X in (makensis.exe) do set MAKENSIS=%%~$PATH:X
if not defined MAKENSIS if exist "%ProgramFiles(x86)%\NSIS\makensis.exe" set MAKENSIS=%ProgramFiles(x86)%\NSIS\makensis.exe
if not defined MAKENSIS if exist "%ProgramFiles%\NSIS\makensis.exe" set MAKENSIS=%ProgramFiles%\NSIS\makensis.exe
if not defined MAKENSIS (
  echo NSIS was not found. Install NSIS 3 from https://nsis.sourceforge.io and run this again.
  goto fail
)
rem sign the program (only when a certificate is set, see SIGNING.md)
call "%~dp0sign.cmd" "dist\LaTeXBuilder\LaTeXBuilder.exe"
if errorlevel 1 goto fail
"%MAKENSIS%" /V3 /DVERSION=%VER% installer.nsi
if errorlevel 1 (
  echo.
  echo makensis reported an error. Read the lines above.
  goto fail
)
call "%~dp0sign.cmd" "installer_output\LaTeXBuilder-Setup-%VER%.exe"
if errorlevel 1 goto fail
echo.
echo Done: installer_output\LaTeXBuilder-Setup-%VER%.exe
echo Silent install: LaTeXBuilder-Setup-%VER%.exe /S   (all users: /S /AllUsers)
if not defined LB_NOPAUSE pause
exit /b 0
:fail
if not defined LB_NOPAUSE pause
exit /b 1
