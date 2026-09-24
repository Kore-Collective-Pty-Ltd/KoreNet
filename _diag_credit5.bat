@echo off
echo === credit-reconciler endpoints (is anything backing the service?) ===
C:\Users\BryanMaiden\.kube\kubectl.exe get endpoints credit-reconciler -n korenet 2>&1

echo.
echo === pods backing credit-reconciler in korenet ns ===
C:\Users\BryanMaiden\.kube\kubectl.exe get pods -n korenet -l app=credit-reconciler 2>&1
C:\Users\BryanMaiden\.kube\kubectl.exe get pods -n korenet 2>&1 | findstr /i "credit-reconciler"

echo.
echo === deployments matching credit-reconciler in korenet ns ===
C:\Users\BryanMaiden\.kube\kubectl.exe get deployment -n korenet 2>&1 | findstr /i "credit-reconciler"

echo.
echo === service selector ===
C:\Users\BryanMaiden\.kube\kubectl.exe get svc credit-reconciler -n korenet -o jsonpath="selector: {.spec.selector}" 2>&1
