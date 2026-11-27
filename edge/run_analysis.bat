@echo off
rem Chuan bi moi truong va phan tich tu the tren video da quay (edge\datasets\raw).
rem Ket qua: edge\runs\analysis_lite\report.md ; log: edge\runs\run_log.txt
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist runs mkdir runs
set LOG=runs\run_log.txt
echo === START %date% %time% > %LOG%

set PY=
for %%v in (3.12 3.11 3.10) do (
  if not defined PY (
    py -%%v -c "import sys" >nul 2>&1 && set "PY=py -%%v"
  )
)
if not defined PY (
  python -c "import sys; assert (3,9) <= sys.version_info[:2] <= (3,12)" >nul 2>&1 && set "PY=python"
)
if not defined PY (
  echo [ERROR] Khong tim thay Python 3.10-3.12 >> %LOG%
  py -0 >> %LOG% 2>&1
  python --version >> %LOG% 2>&1
  goto end
)
echo Python: %PY% >> %LOG%
%PY% --version >> %LOG% 2>&1

if not exist .venv (
  echo === Tao .venv >> %LOG%
  %PY% -m venv .venv >> %LOG% 2>&1
)
echo === pip install >> %LOG%
.venv\Scripts\python -m pip install --upgrade pip >> %LOG% 2>&1
.venv\Scripts\python -m pip install -r requirements.txt >> %LOG% 2>&1
.venv\Scripts\python -c "import mediapipe, cv2; print('mediapipe', mediapipe.__version__, 'opencv', cv2.__version__)" >> %LOG% 2>&1 || goto end

echo === pytest >> %LOG%
.venv\Scripts\python -m pytest tests -q >> %LOG% 2>&1
echo === extract_features >> %LOG%
.venv\Scripts\python scripts\extract_features.py %* >> %LOG% 2>&1
echo === analyze >> %LOG%
.venv\Scripts\python scripts\analyze.py >> %LOG% 2>&1

:end
echo === DONE %date% %time% >> %LOG%
echo Xong. Xem edge\runs\run_log.txt
