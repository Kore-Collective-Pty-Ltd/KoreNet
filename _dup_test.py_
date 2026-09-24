import urllib.request, json

login_data = json.dumps({"username":"admin","password":"NotMyCircu$_NotMyMonkey$"}).encode()
r = urllib.request.urlopen(urllib.request.Request("http://korenet-api/api/v1/auth/login", data=login_data, headers={"Content-Type":"application/json"}))
token = json.loads(r.read())["access_token"]
print("Login OK")

payload = json.dumps({"name":"DupTest","account_number":"DUP888","bic":"DUPBIC","bank_name":"Dup Bank"}).encode()
headers = {"Content-Type":"application/json","Authorization":"Bearer "+token}

results = []
for i in range(5):
    req = urllib.request.Request("http://korenet-api/api/v1/beneficiaries", data=payload, headers=headers)
    try:
        r2 = urllib.request.urlopen(req)
        d = json.loads(r2.read())
        results.append("200 id=" + str(d.get("beneficiary_id")))
    except urllib.error.HTTPError as e:
        results.append("ERROR " + str(e.code) + " " + e.read()[:100].decode())

for i, res in enumerate(results):
    print("Call", i+1, ":", res)
