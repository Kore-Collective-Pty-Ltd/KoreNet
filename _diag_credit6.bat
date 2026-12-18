@echo off
echo === credit-reconciler deployment image in korenet ns ===
C:\Users\BryanMaiden\.kube\kubectl.exe get deployment credit-reconciler -n korenet -o jsonpath="image: {.spec.template.spec.containers[0].image}%0areplicas: {.spec.replicas}%0acommand: {.spec.template.spec.containers[0].command}%0aargs: {.spec.template.spec.containers[0].args}" 2>&1

echo.
echo === CronJob in korenet ns ===
C:\Users\BryanMaiden\.kube\kubectl.exe get cronjob -n korenet 2>&1 | findstr "credit\|reconcil"

echo.
echo === logs from failing credit-reconciler CronJob pod in korenet ns ===
C:\Users\BryanMaiden\.kube\kubectl.exe logs credit-reconciler-29641270-895hv -n korenet --tail=30 2>&1

echo.
echo === describe failing credit-reconciler CronJob pod in korenet ns ===
C:\Users\BryanMaiden\.kube\kubectl.exe describe pod credit-reconciler-29641270-895hv -n korenet 2>&1 | findstr "Image:\|Exit Code\|Reason\|Command\|Args\|Message\|Last State\|State:"

echo.
echo === logs from korenet-credit-reconciler pod in default ns ===
C:\Users\BryanMaiden\.kube\kubectl.exe logs korenet-credit-reconciler-29641260-hz96h -n default 2>&1
