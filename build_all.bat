@echo off
rem Builds the program and the NSIS installer in one go: build_exe.bat, then build_nsis.bat.
rem Usage from cmd:  build_all.bat                 (version 2.5.1, installs or updates the Python packages first)
rem                  build_all.bat 2.6.0           (another version number)
rem                  build_all.bat 2.5.1 nopip     (without updating the Python packages)
cd /d "%~dp0"
set LB_NOPAUSE=1
call build_exe.bat %~2
if errorlevel 1 goto fail
call build_nsis.bat %~1
if errorlevel 1 goto fail
set LB_NOPAUSE=
echo.
echo All done: dist\LaTeXBuilder\LaTeXBuilder.exe and the installer in installer_output
pause
exit /b 0
:fail
set LB_NOPAUSE=
echo.
echo The build stopped. Read the messages above.
pause
exit /b 1
