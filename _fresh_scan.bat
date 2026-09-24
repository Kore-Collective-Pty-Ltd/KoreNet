@echo off
echo === All CronJobs in korenet namespace ===
C:\Users\BryanMaiden\.kube\kubectl.exe get cronjob -n korenet 2>&1

echo.
echo === Unhealthy pods in korenet namespace ===
C:\Users\BryanMaiden\.kube\kubectl.exe get pods -n korenet --no-headers 2>&1 | findstr /v " 1/1 \| 2/2 \| 3/3 \| 4/4 \| 5/5 " | findstr /v "Completed\|Terminating"

echo.
echo === Unhealthy pods in default namespace ===
C:\Users\BryanMaiden\.kube\kubectl.exe get pods -n default --no-headers 2>&1 | findstr /v " 1/1 \| 2/2 \| 3/3 \| 4/4 \| 5/5 " | findstr /v "Completed\|Terminating"
