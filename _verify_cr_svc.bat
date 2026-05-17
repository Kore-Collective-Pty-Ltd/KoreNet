@echo off
echo === Verify service targetPort ===
C:\Users\BryanMaiden\.kube\kubectl.exe get svc credit-reconciler -n korenet -o jsonpath="{.spec.ports[0].targetPort}" 2>&1
echo.
echo.
echo === Verify endpoint updated ===
C:\Users\BryanMaiden\.kube\kubectl.exe get endpoints credit-reconciler -n korenet 2>&1
