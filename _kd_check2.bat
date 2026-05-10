@echo off
echo === accounts-orchestrator ===
C:\Users\BryanMaiden\.kube\kubectl.exe describe pod korenet-accounts-orchestrator-84c67f7bbf-rvvnt -n default 2>&1 | findstr /i "image\|args\|command\|state\|reason\|exit\|error"

echo.
echo === korenet-koremesh images ===
C:\Users\BryanMaiden\.kube\kubectl.exe get deployment korenet-koremesh -n default -o jsonpath="{.spec.template.spec.containers[0].image}" 2>&1

echo.
echo === korenet-escrow current args ===
C:\Users\BryanMaiden\.kube\kubectl.exe get deployment korenet-escrow -n default -o jsonpath="{.spec.template.spec.containers[0].args[0]}" 2>&1

echo.
echo === korenet-korefleet current args ===
C:\Users\BryanMaiden\.kube\kubectl.exe get deployment korenet-korefleet -n default -o jsonpath="{.spec.template.spec.containers[0].args[0]}" 2>&1

echo.
echo === korenet-accounts-orchestrator current args ===
C:\Users\BryanMaiden\.kube\kubectl.exe get deployment korenet-accounts-orchestrator -n default -o jsonpath="{.spec.template.spec.containers[0].args[0]}" 2>&1
