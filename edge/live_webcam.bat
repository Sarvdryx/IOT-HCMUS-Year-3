@echo off
rem Xem tu the truc tiep bang webcam laptop (chay run_analysis.bat truoc de co .venv va nguong).
rem Phim: C hieu chinh 5s (ngoi thang) - D demo x90 - R ghi CSV - +/- khoang cach gia - Q thoat
rem Dung ESP32-CAM: live_webcam.bat --source http://192.168.1.88:81/stream
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist .venv\Scripts\python.exe (
  echo Chua co .venv - hay chay run_analysis.bat truoc.
  pause
  exit /b 1
)
.venv\Scripts\python scripts\live_posture.py %*
pause
