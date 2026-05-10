@echo off
echo === KORENET-BONDS DESCRIBE ===
C:\Users\BryanMaiden\.kube\kubectl.exe describe pod korenet-bonds-58bdc68587-7g9vh -n default 2>&1 | findstr /i "image\|state\|reason\|message\|exit\|signal\|error\|started\|liveness\|readiness\|restart"

echo.
echo === KORENET-BONDS LOGS ===
C:\Users\BryanMaiden\.kube\kubectl.exe logs korenet-bonds-58bdc68587-7g9vh -n default --tail=30 2>&1

echo.
echo === KORENET-BONDS PREV LOGS ===
C:\Users\BryanMaiden\.kube\kubectl.exe logs korenet-bonds-58bdc68587-7g9vh -n default --previous --tail=30 2>&1

echo.
echo === KOREID DESCRIBE ===
C:\Users\BryanMaiden\.kube\kubectl.exe describe pod koreid-84f44dd4c6-vr4cc -n default 2>&1 | findstr /i "image\|state\|reason\|message\|exit\|signal\|error"

echo.
echo === KOREID LOGS ===
C:\Users\BryanMaiden\.kube\kubectl.exe logs koreid-84f44dd4c6-vr4cc -n default --previous --tail=30 2>&1
