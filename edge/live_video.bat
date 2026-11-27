@echo off
rem Xem nhan dien tu the tren video da quay (thay cho webcam). Goc duoi man hinh hien nhan that (truth).
rem Phim: C hieu chinh 5s - D demo x90 - R ghi CSV - +/- khoang cach gia - Q thoat
rem Mac dinh: tat ca video trong datasets\raw. Hoac: live_video.bat --source datasets\raw\p01_s01_45_bright.mp4
rem Lay hinh tu ESP32 gia: live_video.bat --source http://127.0.0.1:81/stream
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist .venv\Scripts\python.exe (
  echo Chua co .venv - hay chay run_analysis.bat truoc.
  pause
  exit /b 1
)
set SRC=datasets\raw
echo %* | findstr /c:"--source" >nul && set SRC=
if defined SRC (
  .venv\Scripts\python scripts\live_posture.py --source %SRC% %*
) else (
  .venv\Scripts\python scripts\live_posture.py %*
)
pause
