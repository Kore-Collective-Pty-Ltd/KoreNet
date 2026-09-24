@echo off
echo === bitcoin.conf ConfigMap ===
C:\Users\BryanMaiden\.kube\kubectl.exe get configmap bitcoin-supersonic-config -n bitcoin-supersonic -o yaml 2>&1

echo.
echo === Node name for bitcoin-supersonic-0 ===
C:\Users\BryanMaiden\.kube\kubectl.exe get pod bitcoin-supersonic-0 -n bitcoin-supersonic -o jsonpath="{.spec.nodeName}" 2>&1
