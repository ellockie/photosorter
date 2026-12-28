@echo off
rem The pipeline dashboard in its own window (pywebview), which _photosorter_ui.bat now
rem does by default. This one opens the window even with "open_browser": false.
call "%~dp0_photosorter_ui.bat" --window %*
exit /b %ERRORLEVEL%
