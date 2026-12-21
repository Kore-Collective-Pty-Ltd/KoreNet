@echo off
echo === stripehook-65d9d8db44-x5mwm full describe ===
C:\Users\BryanMaiden\.kube\kubectl.exe describe pod stripehook-65d9d8db44-x5mwm -n bitcoin-supersonic 2>&1

echo.
echo === stripehook deployment image comparison ===
C:\Users\BryanMaiden\.kube\kubectl.exe get deployment stripehook -n bitcoin-supersonic -o jsonpath="Image: {.spec.template.spec.containers[0].image}%0aRestartPolicy: {.spec.template.spec.restartPolicy}" 2>&1
