import subprocess, json, sys

result = subprocess.run(["C:/Users/BryanMaiden/kubectl.exe","get","ingress","-n","default","-o","json"], capture_output=True, text=True)
data = json.loads(result.stdout)
targets = {"acquisition-bond-grpc","admin-grpc","assets","blockchain-monitor-grpc","cc-ui","command","control","entities","entitires","frontend","korecard-grpc","koreops","moneysupply","ops","partners"}
for ing in data["items"]:
    for rule in ing.get("spec",{}).get("rules",[]):
        h = rule.get("host","").replace(".korenet.cloud","")
        if h in targets:
            svc = rule["http"]["paths"][0]["backend"]["service"]
            print(f'{h} -> svc:{svc["name"]}:{svc["port"]["number"]}  (ingress:{ing["metadata"]["name"]})')
