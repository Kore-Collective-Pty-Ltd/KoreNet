@echo off
echo === Job status - credit-reconciler-test-1 (korenet ns) ===
C:\Users\BryanMaiden\.kube\kubectl.exe get job credit-reconciler-test-1 -n korenet 2>&1

echo.
echo === Job status - korenet-credit-reconciler-test-1 (default ns) ===
C:\Users\BryanMaiden\.kube\kubectl.exe get job korenet-credit-reconciler-test-1 -n default 2>&1

echo.
echo === Pod status for test jobs ===
C:\Users\BryanMaiden\.kube\kubectl.exe get pods -n korenet --no-headers 2>&1 | findstr "credit-reconciler-test-1"
C:\Users\BryanMaiden\.kube\kubectl.exe get pods -n default --no-headers 2>&1 | findstr "korenet-credit-reconciler-test-1"

echo.
echo === Logs from korenet ns test pod ===
for /f "tokens=1" %%p in ('C:\Users\BryanMaiden\.kube\kubectl.exe get pods -n korenet --no-headers 2^>^&1 ^| findstr "credit-reconciler-test-1"') do (
    C:\Users\BryanMaiden\.kube\kubectl.exe logs %%p -n korenet 2>&1
)

echo.
echo === Logs from default ns test pod ===
for /f "tokens=1" %%p in ('C:\Users\BryanMaiden\.kube\kubectl.exe get pods -n default --no-headers 2^>^&1 ^| findstr "korenet-credit-reconciler-test-1"') do (
    C:\Users\BryanMaiden\.kube\kubectl.exe logs %%p -n default 2>&1
)
