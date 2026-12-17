@echo off
rem Makes installer_output\LaTeXBuilder-Setup-<version>.exe with Inno Setup 6 (the version number is in latexBuilder\version.txt) from dist\LaTeXBuilder (an alternative to build_nsis.bat).
rem Run build_exe.bat first.
cd /d "%~dp0"
if not exist "dist\LaTeXBuilder\LaTeXBuilder.exe" (
  echo dist\LaTeXBuilder\LaTeXBuilder.exe was not found. Run build_exe.bat first.
  goto fail
)
set ISCC="%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist %ISCC% set ISCC="%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not exist %ISCC% set ISCC="%LocalAppData%\Programs\Inno Setup 6\ISCC.exe"
if not exist %ISCC% (
  echo Inno Setup 6 was not found. Install it from https://jrsoftware.org/isdl.php and run this again.
  goto fail
)
%ISCC% installer.iss
if errorlevel 1 (
  echo Inno Setup reported an error. Read the lines above.
  goto fail
)
echo.
echo Done. The installer is in installer_output
if not defined LB_NOPAUSE pause
exit /b 0
:fail
if not defined LB_NOPAUSE pause
exit /b 1
