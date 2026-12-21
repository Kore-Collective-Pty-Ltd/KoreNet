@echo off
echo --- kip-monitoring ---
C:\Users\BryanMaiden\.kube\kubectl.exe get pods -n kip-monitoring --no-headers 2>&1 | findstr /v " 1/1 \| 2/2 \| 3/3 \| 4/4 \| 5/5 \| 6/6 " | findstr /v "Completed"

echo.
echo --- bitcoin-supersonic-0 recent events ---
C:\Users\BryanMaiden\.kube\kubectl.exe get events -n bitcoin-supersonic --field-selector involvedObject.name=bitcoin-supersonic-0 --sort-by=.lastTimestamp 2>&1 | tail -10

echo.
echo --- bitcoin-supersonic-0 last log lines ---
C:\Users\BryanMaiden\.kube\kubectl.exe logs bitcoin-supersonic-0 -n bitcoin-supersonic --tail=5 2>&1
