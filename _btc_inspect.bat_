@echo off
echo === StatefulSet spec (resources + probes) ===
C:\Users\BryanMaiden\.kube\kubectl.exe get statefulset bitcoin-supersonic -n bitcoin-supersonic -o json 2>&1

echo.
echo === Node capacity for bitcoin-supersonic-0 pod ===
for /f "tokens=*" %%n in ('C:\Users\BryanMaiden\.kube\kubectl.exe get pod bitcoin-supersonic-0 -n bitcoin-supersonic -o jsonpath="{.spec.nodeName}" 2^>^&1') do (
  C:\Users\BryanMaiden\.kube\kubectl.exe get node %%n -o jsonpath="Node: {.metadata.name}%0aAllocatable memory: {.status.allocatable.memory}%0aCapacity memory: {.status.capacity.memory}" 2>&1
)

echo.
echo === PVC status ===
C:\Users\BryanMaiden\.kube\kubectl.exe get pvc -n bitcoin-supersonic 2>&1
