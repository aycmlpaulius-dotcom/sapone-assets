@echo off
chcp 65001 >nul
cd /d "%~dp0"
where node >nul 2>nul
if errorlevel 1 goto py
start "" http://localhost:8080
node tools\serve.mjs 8080
goto end
:py
where py >nul 2>nul
if errorlevel 1 goto none
start "" http://localhost:8080
py -m http.server 8080 --directory game
goto end
:none
echo Reikia Node.js: https://nodejs.org
:end
pause
