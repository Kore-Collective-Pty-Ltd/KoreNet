@echo off
echo === logs (previous) credit-reconciler CronJob pod in korenet ns ===
C:\Users\BryanMaiden\.kube\kubectl.exe logs credit-reconciler-29641270-895hv -n korenet --previous 2>&1

echo.
echo === logs (current) credit-reconciler CronJob pod in korenet ns ===
C:\Users\BryanMaiden\.kube\kubectl.exe logs credit-reconciler-29641270-895hv -n korenet 2>&1

echo.
echo === describe credit-reconciler CronJob pod in korenet ns ===
C:\Users\BryanMaiden\.kube\kubectl.exe describe pod credit-reconciler-29641270-895hv -n korenet 2>&1

echo.
echo === logs (previous) korenet-credit-reconciler CronJob pod in default ns ===
C:\Users\BryanMaiden\.kube\kubectl.exe logs korenet-credit-reconciler-29641270-ml7bz -n default --previous 2>&1

echo.
echo === describe korenet-credit-reconciler CronJob pod in default ns ===
C:\Users\BryanMaiden\.kube\kubectl.exe describe pod korenet-credit-reconciler-29641270-ml7bz -n default 2>&1 | findstr /i "Image:\|State:\|Exit Code:\|Reason:\|Message:\|Command:\|Args:\|Restart\|Last State"
