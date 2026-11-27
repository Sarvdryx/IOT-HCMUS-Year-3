@echo off
rem Dung cac tien trinh do start_dev.bat mo (database Docker van chay; them --db de dung ca DB).
cd /d "%~dp0"
for %%t in (AIOT-edge-worker AIOT-fake-esp32 AIOT-frontend AIOT-backend AIOT-typecheck) do (
  taskkill /FI "WINDOWTITLE eq %%t*" /T /F >nul 2>&1
)
if /i "%1"=="--db" ( pushd database & docker compose -p aiot-dev -f docker-compose.yml -f docker-compose.dev.yml stop & popd )
echo Da dung.
timeout /t 2 >nul
