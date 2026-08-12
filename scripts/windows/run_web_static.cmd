@echo off
set PORT=3000
set HOSTNAME=0.0.0.0
cd /d "%~dp0..\.."
"C:\Program Files\nodejs\node.exe" scripts\windows\serve_web_static.js
