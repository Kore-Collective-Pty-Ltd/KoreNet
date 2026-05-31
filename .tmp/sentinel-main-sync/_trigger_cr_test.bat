@echo off
echo === Trigger manual test job from credit-reconciler CronJob (korenet ns) ===
C:\Users\BryanMaiden\.kube\kubectl.exe create job --from=cronjob/credit-reconciler credit-reconciler-test-1 -n korenet 2>&1

echo.
echo === Trigger manual test job from korenet-credit-reconciler CronJob (default ns) ===
C:\Users\BryanMaiden\.kube\kubectl.exe create job --from=cronjob/korenet-credit-reconciler korenet-credit-reconciler-test-1 -n default 2>&1
