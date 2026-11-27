@echo off
rem Gia lap ESP32-CAM bang video da quay: http://127.0.0.1:81/stream + UDP [wifi-status] cong 4210.
rem Mac dinh phat lan luot 3 video trong datasets\raw, lap lai. Ctrl+C de dung.
rem Chon 1 video: fake_esp32.bat --video datasets\raw\p01_s02_45_lamp.mp4
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist .venv\Scripts\python.exe (
  echo Chua co .venv - hay chay run_analysis.bat truoc.
  pause
  exit /b 1
)
.venv\Scripts\python scripts\fake_esp32.py %*
pause
