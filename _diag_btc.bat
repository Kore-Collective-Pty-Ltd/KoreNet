@echo off
echo === bitcoin-supersonic-0 last exit reason ===
C:\Users\BryanMaiden\.kube\kubectl.exe get pod bitcoin-supersonic-0 -n bitcoin-supersonic -o jsonpath="Last State: {.status.containerStatuses[0].lastState.terminated.reason} ExitCode: {.status.containerStatuses[0].lastState.terminated.exitCode} FinishedAt: {.status.containerStatuses[0].lastState.terminated.finishedAt}" 2>&1
echo.

echo.
echo === bitcoin-supersonic-0 recent events ===
C:\Users\BryanMaiden\.kube\kubectl.exe get events -n bitcoin-supersonic --field-selector involvedObject.name=bitcoin-supersonic-0 --sort-by=.lastTimestamp 2>&1

echo.
echo === bitcoin-supersonic-0 tail logs ===
C:\Users\BryanMaiden\.kube\kubectl.exe logs bitcoin-supersonic-0 -n bitcoin-supersonic --tail=10 2>&1
