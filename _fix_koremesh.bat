@echo off
echo === Fix korenet-koremesh image: latest -> 77.7.7 ===
C:\Users\BryanMaiden\.kube\kubectl.exe set image deployment/korenet-koremesh koremesh=korenetsacr.azurecr.io/korenet-koremesh:77.7.7 -n default 2>&1

echo.
echo === Fix korenet-korenet-msteams (also crashing) ===
C:\Users\BryanMaiden\.kube\kubectl.exe logs -n default korenet-korenet-msteams-549dbb9689-xfhx6 --previous --tail=15 2>&1

echo.
echo === Wait 15s then check status ===
timeout /t 15 /nobreak
C:\Users\BryanMaiden\.kube\kubectl.exe get pods -n default 2>&1 | findstr /i "CrashLoop BackOff Error ImagePull 0/" | findstr /v "Completed"
