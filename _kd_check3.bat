@echo off
echo === escrow new pod logs ===
C:\Users\BryanMaiden\.kube\kubectl.exe logs korenet-escrow-79c958b7bf-p95vh -n default --tail=10 2>&1

echo.
echo === credit-settlement logs ===
C:\Users\BryanMaiden\.kube\kubectl.exe logs korenet-credit-settlement-29639730-j2tw4 -n default --tail=10 2>&1

echo.
echo === escrow deployment current args ===
C:\Users\BryanMaiden\.kube\kubectl.exe get deployment korenet-escrow -n default -o jsonpath="{.spec.template.spec.containers[0].args[0]}" 2>&1

echo.
echo === accounts-orchestrator new pod status ===
C:\Users\BryanMaiden\.kube\kubectl.exe get pods -n default -l app.kubernetes.io/name=accounts-orchestrator 2>&1
