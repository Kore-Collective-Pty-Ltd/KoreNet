p="/tmp/runner/Scripts/rb_bank_onboard_shadow_001.py"
s=open(p).read()
# bank-agent probes (first block, ~line 794)
old1='''                        "livenessProbe": {
                            "httpGet": {"path": "/health", "port": "http"},
                            "initialDelaySeconds": 5,
                            "periodSeconds": 30,
                            "timeoutSeconds": 5,
                            "failureThreshold": 5,
                        },
                        "readinessProbe": {
                            "httpGet": {"path": "/readyz", "port": "http"},
                            "initialDelaySeconds": 5,
                            "periodSeconds": 10,
                            "timeoutSeconds": 5,
                        },'''
new1='''                        "livenessProbe": {
                            "httpGet": {"path": "/health", "port": "http"},
                            "initialDelaySeconds": 60,
                            "periodSeconds": 30,
                            "timeoutSeconds": 10,
                            "failureThreshold": 10,
                        },
                        "readinessProbe": {
                            "httpGet": {"path": "/readyz", "port": "http"},
                            "initialDelaySeconds": 30,
                            "periodSeconds": 10,
                            "timeoutSeconds": 10,
                            "failureThreshold": 6,
                        },'''
assert s.count(old1)==1, s.count(old1)
s=s.replace(old1,new1)
open(p,"w").write(s)
import ast; ast.parse(s); print("PATCHED probes")
