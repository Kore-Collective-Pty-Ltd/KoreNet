@echo off
echo === Liveness probe config ===
C:\Users\BryanMaiden\.kube\kubectl.exe get statefulset bitcoin-supersonic -n bitcoin-supersonic --output=jsonpath="failureThreshold: {.spec.template.spec.containers[0].livenessProbe.failureThreshold}" 2>&1
echo.

echo.
echo === bitcoin-supersonic pods ===
C:\Users\BryanMaiden\.kube\kubectl.exe get pods -n bitcoin-supersonic 2>&1

echo.
echo === bitcoin-supersonic-0 events ===
C:\Users\BryanMaiden\.kube\kubectl.exe get events -n bitcoin-supersonic --field-selector involvedObject.name=bitcoin-supersonic-0 --sort-by=.lastTimestamp 2>&1
