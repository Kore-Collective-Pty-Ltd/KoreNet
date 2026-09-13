
@echo off
setlocal
cd /d "%~dp0"
set "KORENET_SHADOW_MODE=true"
set "KORENET_MONITOR_HOST=127.0.0.1"
set "KORENET_MONITOR_PORT=8090"
set "KORENET_MONITOR_INTERVAL_SECONDS=30"
set "KORENET_MONITOR_TIMEOUT_SECONDS=5"
set "KORENET_MONITOR_DATA_DIR=data"
set "KORENET_TENANT_ID=local-development"
set KORENET_MONITOR_TARGETS_JSON=[{"name":"self","url":"http://127.0.0.1:8090/health","expectedStatus":200}]

python korenet\tests\test_all.py
if errorlevel 1 exit /b %errorlevel%

echo Starting KoreNet shadow monitor at http://127.0.0.1:8090/health
python korenet\ops\controller.py
