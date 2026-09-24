@echo off
echo === bitcoin-supersonic ConfigMap FULL ===
C:\Users\BryanMaiden\.kube\kubectl.exe get configmap bitcoin-supersonic-config -n bitcoin-supersonic -o yaml 2>&1

echo.
echo === StatefulSet memory limit ===
C:\Users\BryanMaiden\.kube\kubectl.exe get statefulset bitcoin-supersonic -n bitcoin-supersonic -o jsonpath="{.spec.template.spec.containers[0].resources}" 2>&1
echo.

echo.
echo === Node allocatable memory ===
C:\Users\BryanMaiden\.kube\kubectl.exe get node aks-bitcoincore-20928887-vmss000002 -o jsonpath="{.status.allocatable.memory}" 2>&1
echo.
