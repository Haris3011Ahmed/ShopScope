@echo off
REM Builds ssengine, ShopScope's C++ engine, on Windows (needs MinGW-w64 g++ on PATH).
cd /d "%~dp0.."
g++ -std=c++17 -O2 -Wall -Wextra -static app\engine\*.cpp -o app\engine\ssengine.exe || exit /b 1
echo ssengine built: app\engine\ssengine.exe
