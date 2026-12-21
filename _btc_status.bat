@echo off
echo === bitcoin-supersonic-0 current status ===
C:\Users\BryanMaiden\.kube\kubectl.exe get pod bitcoin-supersonic-0 -n bitcoin-supersonic 2>&1

echo.
echo === bitcoin-supersonic-0 restart count and last state ===
C:\Users\BryanMaiden\.kube\kubectl.exe get pod bitcoin-supersonic-0 -n bitcoin-supersonic -o jsonpath="{.status.containerStatuses[0]}" 2>&1
echo.

echo.
echo === bitcoin-supersonic ConfigMap current values ===
C:\Users\BryanMaiden\.kube\kubectl.exe get configmap bitcoin-supersonic-config -n bitcoin-supersonic -o yaml 2>&1 | findstr /i "dbcache\|maxmempool\|maxsig\|prune\|txindex\|rpc"

echo.
echo === Node allocatable memory on bitcoin-supersonic node ===
C:\Users\BryanMaiden\.kube\kubectl.exe get pod bitcoin-supersonic-0 -n bitcoin-supersonic -o jsonpath="{.spec.nodeName}" 2>&1
echo.
