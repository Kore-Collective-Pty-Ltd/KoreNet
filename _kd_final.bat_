@echo off
echo === bitcoin-supersonic namespace ==="
C:\Users\BryanMaiden\.kube\kubectl.exe get pods -n bitcoin-supersonic 2>&1

echo.
echo === stripehook pod logs ===
C:\Users\BryanMaiden\.kube\kubectl.exe get pods -A 2>&1 | findstr "stripehook"

echo.
echo === All namespaces remaining issues ===
C:\Users\BryanMaiden\.kube\kubectl.exe get pods -A 2>&1 | findstr /i "CrashLoop BackOff Error ImagePull 0/" | findstr /v "Completed ContainerCreating"
