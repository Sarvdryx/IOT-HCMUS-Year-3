@echo off
rem ======================================================================
rem  Chay toan bo he thong o che do dev tren may Windows voi ESP32-CAM that
rem    1. PostgreSQL trong Docker (cong 5434, project aiot-dev, volume rieng)  database\.env
rem    2. Backend FastAPI chay truc tiep  :8000  (nghe UDP 4210 de tu tim ESP32-CAM)  backend\.env
rem    3. Frontend Vite                   :5173
rem    4. Edge AI worker (MediaPipe): tu tim ESP32-CAM qua backend, phat lai anh o :81/stream
rem       cho trang web, POST /api/v1/edge/state
rem  ESP32-CAM phai cung mang Wi-Fi voi may nay. Khong can nhap IP o dau ca.
rem  Log: .devlogs\*.log      Dung: stop_dev.bat
rem ======================================================================
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "ROOT=%~dp0"
set PYTHONUTF8=1
rem Ghi log Python ngay lap tuc (khong giu trong bo dem) de .devlogs luon cap nhat
set PYTHONUNBUFFERED=1
if not exist .devlogs mkdir .devlogs
set "LOG=%ROOT%.devlogs\start.log"
echo === START %date% %time% > "%LOG%"

if not exist backend\.env (
  echo Tao database\.env va backend\.env cho moi truong dev ...
  py -3 tools\make_dev_env.py >> "%LOG%" 2>&1 || ( echo [ERROR] tools\make_dev_env.py >> "%LOG%" & goto fail )
)
if not exist edge\.venv\Scripts\python.exe (
  echo Tao edge\.venv lan dau ^(mediapipe, opencv^) ...
  py -3.11 -m venv edge\.venv >> "%LOG%" 2>&1 || py -3.12 -m venv edge\.venv >> "%LOG%" 2>&1 || py -3.10 -m venv edge\.venv >> "%LOG%" 2>&1
  edge\.venv\Scripts\python -m pip install -q -r edge\requirements.txt >> "%LOG%" 2>&1 || ( echo [ERROR] cai edge\requirements.txt >> "%LOG%" & goto fail )
)
echo [1/4] Docker + PostgreSQL ...
rem Docker vua cai thi cua so nay chua thay PATH moi: tu them thu muc cua docker.exe
where docker >nul 2>&1 || if exist "%LOCALAPPDATA%\Programs\DockerDesktop\resources\bin\docker.exe" set "PATH=%LOCALAPPDATA%\Programs\DockerDesktop\resources\bin;%PATH%"
where docker >nul 2>&1 || if exist "%ProgramFiles%\Docker\Docker\resources\bin\docker.exe" set "PATH=%ProgramFiles%\Docker\Docker\resources\bin;%PATH%"
where docker >nul 2>&1
if errorlevel 1 (
  echo [ERROR] May nay chua cai Docker Desktop ^(khong tim thay lenh docker^). >> "%LOG%"
  echo.
  echo [LOI] May nay chua cai Docker Desktop - can no de chay PostgreSQL.
  echo       Cai: winget install -e --id Docker.DockerDesktop  ^(hoac tai tu docker.com^),
  echo       mo Docker Desktop mot lan cho xong cai dat, roi chay lai file nay.
  goto fail
)
set "DOCKER_EXE="
if exist "%ProgramFiles%\Docker\Docker\Docker Desktop.exe" set "DOCKER_EXE=%ProgramFiles%\Docker\Docker\Docker Desktop.exe"
if exist "%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe" set "DOCKER_EXE=%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe"
docker info >nul 2>&1
if errorlevel 1 (
  echo Docker Desktop chua chay - dang mo ... >> "%LOG%"
  if defined DOCKER_EXE ( start "" "%DOCKER_EXE%" ) else ( echo Hay tu mo Docker Desktop, dang cho ... )
  for /l %%i in (1,1,60) do (
    timeout /t 3 /nobreak >nul
    docker info >nul 2>&1 && goto docker_ok
  )
  echo [ERROR] Docker Desktop khong khoi dong duoc >> "%LOG%"
  goto fail
)
:docker_ok
pushd database
docker compose -p aiot-dev -f docker-compose.yml -f docker-compose.dev.yml up -d >> "%LOG%" 2>&1 || ( popd & echo [ERROR] docker compose database >> "%LOG%" & goto fail )
popd

echo [2/4] Backend (lan dau cai thu vien ~2-3 phut) ...
pushd backend
if not exist .venv (
  py -3.11 -m venv .venv >> "%LOG%" 2>&1 || py -3.12 -m venv .venv >> "%LOG%" 2>&1 || py -3.10 -m venv .venv >> "%LOG%" 2>&1
)
.venv\Scripts\python -m pip install -q -r requirements.txt >> "%LOG%" 2>&1
echo --- wait_for_db >> "%LOG%"
.venv\Scripts\python -m app.scripts.wait_for_db >> "%LOG%" 2>&1 || ( popd & goto fail )
echo --- alembic >> "%LOG%"
.venv\Scripts\python -m alembic upgrade head >> "%LOG%" 2>&1 || ( popd & goto fail )
echo --- bootstrap >> "%LOG%"
.venv\Scripts\python -m app.scripts.bootstrap >> "%LOG%" 2>&1
popd
start "AIOT-backend" /min cmd /c "cd /d "%ROOT%backend" && .venv\Scripts\python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000 > "%ROOT%.devlogs\backend.log" 2>&1"

echo [3/4] Frontend (lan dau npm install ~1-2 phut) ...
pushd frontend
if not exist node_modules (
  call npm install >> "%LOG%" 2>&1
)
popd
start "AIOT-frontend" /min cmd /c "cd /d "%ROOT%frontend" && npm run dev -- --host > "%ROOT%.devlogs\frontend.log" 2>&1"
start "AIOT-typecheck" /min cmd /c "cd /d "%ROOT%frontend" && npx vue-tsc -b > "%ROOT%.devlogs\typecheck.log" 2>&1 && echo TYPECHECK OK>> "%ROOT%.devlogs\typecheck.log" || echo TYPECHECK FAILED>> "%ROOT%.devlogs\typecheck.log""

echo [4/4] Edge AI worker (tu tim ESP32-CAM) ...
rem --source auto, EDGE_TOKEN doc tu backend\.env, --post localhost:8000, phat lai anh o :81 (mac dinh)
rem --ignore-distance: HC-SR04 dang do sai (luon ~23 cm) -> bo canh bao "ngoi qua gan"; xoa co nay khi cam bien da dung
start "AIOT-edge-worker" /min cmd /c "cd /d "%ROOT%edge" && .venv\Scripts\python scripts\live_posture.py --headless --ignore-distance > "%ROOT%.devlogs\edge_worker.log" 2>&1"

echo === STARTED %date% %time% >> "%LOG%"
timeout /t 6 /nobreak >nul
start "" http://localhost:5173/app/live
echo.
echo Da chay. Mo http://localhost:5173  (dang nhap: admin / mat khau FIRST_ADMIN_PASSWORD trong backend\.env)
echo Trang Giam sat truc tiep tu hien camera khi worker tim thay ESP32-CAM (xem .devlogs\edge_worker.log).
echo May khac trong LAN: mo http://IP-may-nay:5173 . Firewall: cho Python nhan UDP 4210 va TCP 81, 8000.
echo Log: .devlogs\   Dung tat ca: stop_dev.bat
pause
exit /b 0

:fail
echo === FAILED %date% %time% >> "%LOG%"
echo Loi - xem .devlogs\start.log
pause
exit /b 1
