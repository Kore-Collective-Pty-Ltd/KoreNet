@echo off
setlocal
where pyw >nul 2>nul
if errorlevel 1 (
  pythonw "%~dp0ledger_device_gui.py"
) else (
  pyw -3 "%~dp0ledger_device_gui.py"
)