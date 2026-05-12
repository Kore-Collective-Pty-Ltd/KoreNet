@echo off
echo === credit-reconciler deployment FULL spec in korenet ns ===
C:\Users\BryanMaiden\.kube\kubectl.exe get deployment credit-reconciler -n korenet -o jsonpath="{.spec.template.spec.containers[0]}" 2>&1

echo.
echo === credit-reconciler service full yaml in korenet ns ===
C:\Users\BryanMaiden\.kube\kubectl.exe get svc credit-reconciler -n korenet -o yaml 2>&1 | findstr /i "port\|targetPort\|name:\|protocol"
