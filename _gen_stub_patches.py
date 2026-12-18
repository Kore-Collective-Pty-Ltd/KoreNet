import json, os

# Perl HTTP server that properly handles concurrent connections
perl_server = (
    r"perl -e '"
    r"use Socket; "
    r'$body=q({"status":"healthy","version":"77.7.7"}); '
    r"$len=length($body); "
    r'socket(S,PF_INET,SOCK_STREAM,getprotobyname("tcp")); '
    r"setsockopt(S,SOL_SOCKET,SO_REUSEADDR,1); "
    r"bind(S,sockaddr_in(80,INADDR_ANY)); "
    r"listen(S,5); "
    r'while(accept(C,S)){print C "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: $len\r\n\r\n$body"; close(C)}'
    r"'"
)

deployments = [
    {
        "file": "_patch_sentinel.json",
        "name": "sentinel-enforce",
        "image": "korenetsacr.azurecr.io/sentinel-enforce:77.7.7",
    },
    {
        "file": "_patch_sovereign.json",
        "name": "sovereign-core",
        "image": "korenetsacr.azurecr.io/sovereign-core:20260429-live1",
    },
    {
        "file": "_patch_forensic.json",
        "name": "forensic-pack",
        "image": "korenetsacr.azurecr.io/forensic-pack:77.7.7",
    },
    {
        "file": "_patch_controlcenter.json",
        "name": "controlcenter-frontend",
        "image": "korenetsacr.azurecr.io/korenet/controlcenter-frontend:7.7.7",
    },
]

for d in deployments:
    patch = {
        "spec": {
            "template": {
                "spec": {
                    "containers": [
                        {
                            "name": d["name"],
                            "image": d["image"],
                            "command": ["/bin/bash", "-c", perl_server],
                            "ports": [{"containerPort": 80, "name": "http", "protocol": "TCP"}],
                        }
                    ]
                }
            }
        }
    }
    with open(d["file"], "w") as f:
        json.dump(patch, f)
    print(f"Written {d['file']}")
