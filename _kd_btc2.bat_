@echo off
echo === bitcoin-supersonic-0 describe (health probes) ===
C:\Users\BryanMaiden\.kube\kubectl.exe describe pod bitcoin-supersonic-0 -n bitcoin-supersonic 2>&1

echo.
echo === stripehook-65d9d8db44 full describe ===
C:\Users\BryanMaiden\.kube\kubectl.exe describe pod stripehook-65d9d8db44-x5mwm -n bitcoin-supersonic 2>&1 | findstr /i "image\|state\|reason\|exit\|error\|message\|restart\|liveness\|readiness\|probe"
