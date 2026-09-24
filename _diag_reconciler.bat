@echo off
echo === credit-reconciler pod logs ===
C:\Users\BryanMaiden\.kube\kubectl.exe logs korenet-credit-reconciler-29641260-hz96h -n default --tail=50 2>&1

echo.
echo === credit-reconciler pod describe ===
C:\Users\BryanMaiden\.kube\kubectl.exe describe pod korenet-credit-reconciler-29641260-hz96h -n default 2>&1
