@echo off
C:\Users\BryanMaiden\.kube\kubectl.exe get pods -n default 2>&1 | findstr /i "CrashLoop BackOff Error 0/" | findstr /v "Completed"
