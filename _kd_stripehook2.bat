@echo off
echo === Old healthy stripehook image ===
C:\Users\BryanMaiden\.kube\kubectl.exe get pod stripehook-897d78659-65vwn -n bitcoin-supersonic -o jsonpath="Image: {.spec.containers[0].image}" 2>&1

echo.
echo === Both stripehook replicasets ===
C:\Users\BryanMaiden\.kube\kubectl.exe get replicasets -n bitcoin-supersonic -l app=stripehook 2>&1

echo.
echo === Stripehook deployment selector ===
C:\Users\BryanMaiden\.kube\kubectl.exe get deployment stripehook -n bitcoin-supersonic -o jsonpath="Replicas: {.spec.replicas}%0aSelector: {.spec.selector}" 2>&1
