@echo off
echo === Patch korenet-credit-reconciler CronJob in default ns (fix /health -> /api/v1/health) ===
C:\Users\BryanMaiden\.kube\kubectl.exe patch cronjob korenet-credit-reconciler -n default --type=json --patch-file=C:\Code\KoreNet\KoreNet\_cr_cronjob_default_patch.json 2>&1

echo.
echo === Verify command updated ===
C:\Users\BryanMaiden\.kube\kubectl.exe get cronjob korenet-credit-reconciler -n default -o jsonpath="{.spec.jobTemplate.spec.template.spec.containers[0].command}" 2>&1
echo.
