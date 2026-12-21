@echo off
echo === bitcoin configmap dbcache line ===
C:\Users\BryanMaiden\.kube\kubectl.exe get configmap bitcoin-supersonic-config -n bitcoin-supersonic -o jsonpath="{.data.bitcoin\.conf}" 2>&1 | findstr "dbcache"

echo.
echo === korenet ns credit-reconciler service check ===
C:\Users\BryanMaiden\.kube\kubectl.exe get svc korenet-akskoreneet-korevault-credit-reconciliation -n korenet 2>&1
C:\Users\BryanMaiden\.kube\kubectl.exe get svc credit-reconciler -n korenet 2>&1
C:\Users\BryanMaiden\.kube\kubectl.exe get svc -n korenet 2>&1 | findstr "credit\|reconcil"
