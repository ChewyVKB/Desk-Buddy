@echo off
rem Starts the real Desk Buddy program on this PC, with a drawn robot in your browser.
rem   Start Desk Buddy.cmd          type to it, or press the buttons
rem   Start Desk Buddy.cmd voice    talk to it with this PC's microphone and speakers
setlocal EnableExtensions
title Desk Buddy
set "SOFT=%~dp0software"
set "HOME_=%LOCALAPPDATA%\DeskBuddy"
set "VENV=%HOME_%\python"
set "PY=%VENV%\Scripts\python.exe"
set "MODE=%~1"
set "PARTS=."
if /i "%MODE%"=="voice" set "PARTS=.[robot]"
if not exist "%SOFT%\pyproject.toml" (
  echo The "software" folder has to be next to this file.
  goto stop
)
if exist "%PY%" goto parts

set "NEW="
for %%v in (3.13 3.12 3.14) do if not defined NEW py -%%v -c "" >nul 2>nul && set "NEW=py -%%v"
if not defined NEW python -c "import sys; sys.exit(sys.version_info < (3, 12))" >nul 2>nul && set "NEW=python"
if defined NEW goto make
echo Desk Buddy needs Python 3.12 or newer, and this PC doesn't have it yet.
echo.
choice /c YN /m "Install Python 3.13 from python.org with Windows' own installer (winget)"
if errorlevel 2 goto stop
winget install --exact --id Python.Python.3.13 --scope user
set "NEW=py -3.13"
py -3.13 -c "" >nul 2>nul || set "NEW="%LOCALAPPDATA%\Programs\Python\Python313\python.exe""
%NEW% -c "" >nul 2>nul || (
  echo Python isn't ready yet. Close this window and start this file again.
  goto stop
)

:make
echo Making a place for it in %HOME_%
%NEW% -m venv "%VENV%" || goto failed

:parts
fc /b "%SOFT%\pyproject.toml" "%HOME_%\installed%MODE%.toml" >nul 2>nul && goto run
echo Getting the parts it needs. This happens once and takes a few minutes.
pushd "%SOFT%"
"%PY%" -m pip install --disable-pip-version-check --quiet "%PARTS%" || goto failed
popd
if /i not "%MODE%"=="voice" goto done
echo Getting its ears and voice.
"%PY%" -m deskbuddy fetch robot || goto failed
:done
copy /y "%SOFT%\pyproject.toml" "%HOME_%\installed%MODE%.toml" >nul

:run
echo.
echo Desk Buddy opens in your browser. Close this window to stop it.
echo.
cd /d "%SOFT%"
if /i "%MODE%"=="voice" ("%PY%" -m deskbuddy sim --voice) else ("%PY%" -m deskbuddy sim)
if errorlevel 1 goto failed
goto end

:failed
echo.
echo Something went wrong. The lines above say what.
:stop
echo.
pause
:end
endlocal
