@echo off
echo === credit-reconciler CronJob spec in korenet ns ===
C:\Users\BryanMaiden\.kube\kubectl.exe get cronjob credit-reconciler -n korenet -o yaml 2>&1 | findstr /i "image:\|command:\|args:\|schedule:\|env\|CREDIT\|http\|curl\|port\|URL\|url\|health\|value:"

echo.
echo === credit-reconciler deployment containerPort in korenet ns ===
C:\Users\BryanMaiden\.kube\kubectl.exe get deployment credit-reconciler -n korenet -o jsonpath="{.spec.template.spec.containers[0].ports}" 2>&1

echo.
echo === credit-reconciler deployment liveness probe in korenet ns ===
C:\Users\BryanMaiden\.kube\kubectl.exe get deployment credit-reconciler -n korenet -o jsonpath="{.spec.template.spec.containers[0].livenessProbe}" 2>&1

echo.
echo === logs from credit-reconciler CronJob pod (korenet ns) ===
C:\Users\BryanMaiden\.kube\kubectl.exe logs credit-reconciler-29641270-895hv -n korenet 2>&1

echo.
echo === logs from korenet-credit-reconciler CronJob pod (default ns) ===
C:\Users\BryanMaiden\.kube\kubectl.exe logs korenet-credit-reconciler-29641270-ml7bz -n default 2>&1

echo.
echo === describe credit-reconciler CronJob pod in korenet ns ===
C:\Users\BryanMaiden\.kube\kubectl.exe describe pod credit-reconciler-29641270-895hv -n korenet 2>&1 | findstr /i "Image:\|State:\|Exit Code:\|Reason:\|Message:\|Args:\|Command:"

echo.
echo === describe korenet-credit-reconciler CronJob pod in default ns ===
C:\Users\BryanMaiden\.kube\kubectl.exe describe pod korenet-credit-reconciler-29641270-ml7bz -n default 2>&1 | findstr /i "Image:\|State:\|Exit Code:\|Reason:\|Message:\|Args:\|Command:"
