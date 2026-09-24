@echo off
echo === bitcoin-supersonic-0 logs ===
C:\Users\BryanMaiden\.kube\kubectl.exe logs bitcoin-supersonic-0 -n bitcoin-supersonic --previous --tail=30 2>&1

echo.
echo === stripehook-65d9d8db44-x5mwm logs ===
C:\Users\BryanMaiden\.kube\kubectl.exe logs stripehook-65d9d8db44-x5mwm -n bitcoin-supersonic --previous --tail=30 2>&1

echo.
echo === bitcoin-supersonic-0 describe ===
C:\Users\BryanMaiden\.kube\kubectl.exe describe pod bitcoin-supersonic-0 -n bitcoin-supersonic 2>&1 | findstr /i "image\|state\|reason\|exit\|error\|message\|restart"
