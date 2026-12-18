@echo off
echo === credit-reconciler CronJob FULL YAML in korenet ns ===
C:\Users\BryanMaiden\.kube\kubectl.exe get cronjob credit-reconciler -n korenet -o yaml 2>&1

echo.
echo === korenet-credit-reconciler CronJob FULL YAML in default ns ===
C:\Users\BryanMaiden\.kube\kubectl.exe get cronjob korenet-credit-reconciler -n default -o yaml 2>&1
