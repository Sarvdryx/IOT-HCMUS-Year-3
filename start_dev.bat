@echo off
rem ======================================================================
rem  Chay toan bo he thong o che do dev tren may Windows (khong can ESP32 / camera)
rem    1. PostgreSQL trong Docker (cong 5434, project aiot-dev, volume rieng)  database\.env
rem    2. Backend FastAPI chay truc tiep  :8000       backend\.env
rem    3. Frontend Vite                   :5173
rem    4. Camera bridge / ESP32-CAM gia  :81/stream  edge\scripts\fake_esp32.py
rem       - mac dinh: phat video da quay (edge\datasets\raw)
rem       - start_dev.bat webcam [so]: dung webcam cua may (mac dinh 0)
rem    5. Edge AI worker (MediaPipe) -> POST /api/v1/edge/state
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
for /f "usebackq tokens=1,* delims==" %%a in ("backend\.env") do if "%%a"=="EDGE_TOKEN" set "EDGE_TOKEN=%%b"
set "CAM_ARGS="
set "CAM_DESC=video da quay (edge\datasets\raw)"
if /i "%~1"=="webcam" (
  set "CAM_ARGS=--camera 0"
  if not "%~2"=="" set "CAM_ARGS=--camera %~2"
  set "CAM_DESC=webcam"
)
echo Nguon camera: %CAM_DESC% >> "%LOG%"

echo [1/5] Docker + PostgreSQL ...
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

echo [2/5] Backend (lan dau cai thu vien ~2-3 phut) ...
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

echo [3/5] Frontend (lan dau npm install ~1-2 phut) ...
pushd frontend
if not exist node_modules (
  call npm install >> "%LOG%" 2>&1
)
popd
start "AIOT-frontend" /min cmd /c "cd /d "%ROOT%frontend" && npm run dev -- --host > "%ROOT%.devlogs\frontend.log" 2>&1"
start "AIOT-typecheck" /min cmd /c "cd /d "%ROOT%frontend" && npx vue-tsc -b > "%ROOT%.devlogs\typecheck.log" 2>&1 && echo TYPECHECK OK>> "%ROOT%.devlogs\typecheck.log" || echo TYPECHECK FAILED>> "%ROOT%.devlogs\typecheck.log""

echo [4/5] Camera bridge: %CAM_DESC% ...
start "AIOT-fake-esp32" /min cmd /c "cd /d "%ROOT%edge" && .venv\Scripts\python scripts\fake_esp32.py %CAM_ARGS% > "%ROOT%.devlogs\fake_esp32.log" 2>&1"

echo [5/5] Edge AI worker ...
timeout /t 8 /nobreak >nul
start "AIOT-edge-worker" /min cmd /c "cd /d "%ROOT%edge" && .venv\Scripts\python scripts\live_posture.py --source http://127.0.0.1:81/stream --headless --post http://127.0.0.1:8000/api/v1/edge/state --token %EDGE_TOKEN% > "%ROOT%.devlogs\edge_worker.log" 2>&1"

echo === STARTED %date% %time% >> "%LOG%"
timeout /t 6 /nobreak >nul
start "" http://localhost:5173/app/live
echo.
echo Da chay. Mo http://localhost:5173  (dang nhap: admin / mat khau FIRST_ADMIN_PASSWORD trong backend\.env)
echo Trang Giam sat truc tiep: nhap IP thu cong 127.0.0.1 de xem hinh (may khac trong LAN: IP cua may nay).
echo Nguon camera: %CAM_DESC%
echo Log: .devlogs\   Dung tat ca: stop_dev.bat
pause
exit /b 0

:fail
echo === FAILED %date% %time% >> "%LOG%"
echo Loi - xem .devlogs\start.log
pause
exit /b 1
