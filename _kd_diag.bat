@echo off
echo === CRASHING PODS ===
C:\Users\BryanMaiden\.kube\kubectl.exe get pods -n default 2>&1 | findstr /i "CrashLoop Error BackOff 0/"

echo.
echo === BONDS PREVIOUS LOGS ===
C:\Users\BryanMaiden\.kube\kubectl.exe logs -n default -l app=korenet-bonds --previous --tail=20 2>&1

echo.
echo === BLOCKCHAIN MONITOR LOGS ===
C:\Users\BryanMaiden\.kube\kubectl.exe logs -n default blockchain-monitor-grpc-684f54fd5-2vw4j --previous --tail=20 2>&1

echo.
echo === KOREID LOGS ===
C:\Users\BryanMaiden\.kube\kubectl.exe logs -n default -l app=koreid --previous --tail=20 2>&1

echo.
echo === KOREHQ LOGS ===
C:\Users\BryanMaiden\.kube\kubectl.exe logs -n default -l app=controlcenter --previous --tail=20 2>&1
