@echo off
echo === credit-settlement pod describe ===
C:\Users\BryanMaiden\.kube\kubectl.exe describe pod korenet-credit-settlement-29639730-j2tw4 -n default 2>&1

echo.
echo === credit-settlement pod logs ===
C:\Users\BryanMaiden\.kube\kubectl.exe logs korenet-credit-settlement-29639730-j2tw4 -n default --tail=30 2>&1

echo.
echo === credit-settlement previous logs ===
C:\Users\BryanMaiden\.kube\kubectl.exe logs korenet-credit-settlement-29639730-j2tw4 -n default --previous --tail=30 2>&1
