@echo off
C:\Users\BryanMaiden\.kube\kubectl.exe get node aks-bitcoincore-20928887-vmss000002 --output=jsonpath="{.status.allocatable.memory}" 2>&1
echo.
C:\Users\BryanMaiden\.kube\kubectl.exe describe node aks-bitcoincore-20928887-vmss000002 2>&1 | findstr /i "memory\|Allocatable\|Capacity\|Non-terminated\|Requests\|Limits"
