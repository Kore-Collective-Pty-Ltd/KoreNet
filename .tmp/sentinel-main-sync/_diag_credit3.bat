@echo off
echo === bitcoin configmap current content ===
C:\Users\BryanMaiden\.kube\kubectl.exe get configmap bitcoin-supersonic-config -n bitcoin-supersonic -o jsonpath="{.data.bitcoin\.conf}" 2>&1

echo.
echo === services in korenet namespace (credit/reconcil) ===
C:\Users\BryanMaiden\.kube\kubectl.exe get svc -n korenet 2>&1 | findstr /i "credit\|reconcil\|recon"

echo.
echo === all services in korenet namespace ===
C:\Users\BryanMaiden\.kube\kubectl.exe get svc -n korenet --no-headers 2>&1 | findstr /v "kubernetes"
