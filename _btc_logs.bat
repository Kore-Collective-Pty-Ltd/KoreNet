@echo off
echo --- bitcoin-supersonic-0 recent events ---
C:\Users\BryanMaiden\.kube\kubectl.exe get events -n bitcoin-supersonic --field-selector involvedObject.name=bitcoin-supersonic-0 --sort-by=.lastTimestamp 2>&1

echo.
echo --- bitcoin-supersonic-0 last log lines ---
C:\Users\BryanMaiden\.kube\kubectl.exe logs bitcoin-supersonic-0 -n bitcoin-supersonic --tail=8 2>&1
