@echo off
echo === All namespaces ===
C:\Users\BryanMaiden\.kube\kubectl.exe get namespaces 2>&1

echo.
echo === credit-reconciler service lookup ===
C:\Users\BryanMaiden\.kube\kubectl.exe get svc -A 2>&1 | findstr /i "credit-reconciler\|credit-rec"

echo.
echo === korenet namespace pods (if exists) ===
C:\Users\BryanMaiden\.kube\kubectl.exe get pods -n korenet 2>&1

echo.
echo === credit-reconciler deployment in default ns ===
C:\Users\BryanMaiden\.kube\kubectl.exe get deployment -n default 2>&1 | findstr /i "credit"

echo.
echo === credit-reconciler service in default ns ===
C:\Users\BryanMaiden\.kube\kubectl.exe get svc -n default 2>&1 | findstr /i "credit"
