@echo off
rem The pipeline dashboard in its own window (pywebview) instead of a browser tab.
rem Closing the window stops the server. Same launch otherwise: see _photosorter_ui.bat.
call "%~dp0_photosorter_ui.bat" --window %*
exit /b %ERRORLEVEL%
