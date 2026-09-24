@echo off
echo === Services in korenet namespace matching credit ===
C:\Users\BryanMaiden\.kube\kubectl.exe get svc -n korenet 2>&1 | findstr /i "credit\|reconcil"

echo.
echo === CronJob definition for credit-reconciler ===
C:\Users\BryanMaiden\.kube\kubectl.exe get cronjob -n default 2>&1 | findstr /i "credit"

echo.
echo === Full CronJob spec ===
C:\Users\BryanMaiden\.kube\kubectl.exe get cronjob korenet-credit-reconciler -n default -o jsonpath="schedule: {.spec.schedule}%0aimage: {.spec.jobTemplate.spec.template.spec.containers[0].image}%0acommand: {.spec.jobTemplate.spec.template.spec.containers[0].command}" 2>&1

echo.
echo === korenet-korevault-credit-reconciliation deployment (default ns) ===
C:\Users\BryanMaiden\.kube\kubectl.exe get deployment korenet-korevault-credit-reconciliation -n default -o jsonpath="replicas: {.spec.replicas}%0aimage: {.spec.template.spec.containers[0].image}" 2>&1

echo.
echo === bitcoin-supersonic StatefulSet liveness failureThreshold (verify not reverted) ===
C:\Users\BryanMaiden\.kube\kubectl.exe get statefulset bitcoin-supersonic -n bitcoin-supersonic --output=jsonpath="failureThreshold: {.spec.template.spec.containers[0].livenessProbe.failureThreshold}%0adbcache in configmap:" 2>&1
C:\Users\BryanMaiden\.kube\kubectl.exe get configmap bitcoin-supersonic-config -n bitcoin-supersonic -o jsonpath="{.data.bitcoin\.conf}" 2>&1 | findstr "dbcache\|maxmempool"
