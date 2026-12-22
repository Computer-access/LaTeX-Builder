@echo off
rem LaTeX Builder quick tests. Everything they print goes to test_output.txt; this window shows only the result.
cd /d "%~dp0"
if /i "%~1"=="__logged" goto run
set PYTHONIOENCODING=utf-8
echo Running the tests. This takes several minutes...
call "%~f0" __logged > test_output.txt 2>&1
findstr /b /c:"FAILED TESTS:" test_output.txt
if errorlevel 1 (echo All tests passed.) else (echo Some tests failed.)
echo Details are in test_output.txt.
if not defined LB_NOPAUSE pause
exit /b

:run
python tests\run_quick.py
exit /b
