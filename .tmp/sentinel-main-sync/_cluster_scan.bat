@echo off
echo === FULL CLUSTER SCAN ===
echo.
echo --- default namespace ---
C:\Users\BryanMaiden\.kube\kubectl.exe get pods -n default --no-headers 2>&1 | findstr /v " 1/1 \| 2/2 \| 3/3 \| 4/4 \| 5/5 \| 6/6 " | findstr /v "Completed"
echo.
echo --- kore-system ---
C:\Users\BryanMaiden\.kube\kubectl.exe get pods -n kore-system --no-headers 2>&1 | findstr /v " 1/1 \| 2/2 \| 3/3 \| 4/4 \| 5/5 \| 6/6 " | findstr /v "Completed"
echo.
echo --- bitcoin-supersonic ---
C:\Users\BryanMaiden\.kube\kubectl.exe get pods -n bitcoin-supersonic 2>&1
echo.
echo --- bitcoin-core ---
C:\Users\BryanMaiden\.kube\kubectl.exe get pods -n bitcoin-core --no-headers 2>&1 | findstr /v " 1/1 \| 2/2 \| 3/3 \| 4/4 \| 5/5 \| 6/6 " | findstr /v "Completed"
echo.
echo --- korenet-bridges ---
C:\Users\BryanMaiden\.kube\kubectl.exe get pods -n korenet-bridges --no-headers 2>&1 | findstr /v " 1/1 \| 2/2 \| 3/3 \| 4/4 \| 5/5 \| 6/6 " | findstr /v "Completed"
echo.
echo --- koresafe-wallets ---
C:\Users\BryanMaiden\.kube\kubectl.exe get pods -n koresafe-wallets --no-headers 2>&1 | findstr /v " 1/1 \| 2/2 \| 3/3 \| 4/4 \| 5/5 \| 6/6 " | findstr /v "Completed"
echo.
echo --- korenet-validators ---
C:\Users\BryanMaiden\.kube\kubectl.exe get pods -n korenet-validators --no-headers 2>&1 | findstr /v " 1/1 \| 2/2 \| 3/3 \| 4/4 \| 5/5 \| 6/6 " | findstr /v "Completed"
echo.
echo --- korenet-copilot ---
C:\Users\BryanMaiden\.kube\kubectl.exe get pods -n korenet-copilot --no-headers 2>&1 | findstr /v " 1/1 \| 2/2 \| 3/3 \| 4/4 \| 5/5 \| 6/6 " | findstr /v "Completed"
echo.
echo === DONE ===
