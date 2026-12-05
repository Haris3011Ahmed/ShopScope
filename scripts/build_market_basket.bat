@echo off
setlocal
cd /d "%~dp0\.."
where g++ >nul 2>nul
if errorlevel 1 (
  echo g++ was not found. Install MinGW-w64 and add its bin folder to PATH.
  exit /b 1
)
g++ -std=c++17 -O2 app\cpp\market_basket.cpp -o app\cpp\market_basket.exe
if errorlevel 1 exit /b 1
echo C++ Market Basket engine built successfully.
