@echo off
echo === Setting stripehook to healthy image 10.7.7 ===
C:\Users\BryanMaiden\.kube\kubectl.exe set image deployment/stripehook stripehook=korenetsacr.azurecr.io/stripehook:10.7.7 -n bitcoin-supersonic 2>&1

echo.
echo === Rollout status ===
C:\Users\BryanMaiden\.kube\kubectl.exe rollout status deployment/stripehook -n bitcoin-supersonic --timeout=60s 2>&1

echo.
echo === Pod status ===
C:\Users\BryanMaiden\.kube\kubectl.exe get pods -n bitcoin-supersonic 2>&1
