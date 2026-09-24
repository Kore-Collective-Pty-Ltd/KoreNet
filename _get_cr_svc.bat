@echo off
echo === credit-reconciler service YAML (raw) in korenet ns ===
C:\Users\BryanMaiden\.kube\kubectl.exe get svc credit-reconciler -n korenet -o yaml 2>&1
