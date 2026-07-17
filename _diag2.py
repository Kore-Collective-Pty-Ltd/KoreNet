import urllib.request, json

login_data = json.dumps({"username":"admin","password":"NotMyCircu$_NotMyMonkey$"}).encode()
r = urllib.request.urlopen(urllib.request.Request("http://korenet-api/api/v1/auth/login", data=login_data, headers={"Content-Type":"application/json"}))
token = json.loads(r.read())["access_token"]
print("Login OK")

payload = json.dumps({"name":"DupTest","account_number":"DUP999","bic":"DUPBIC","bank_name":"Dup Bank"}).encode()
headers = {"Content-Type":"application/json","Authorization":"Bearer "+token}

for i in range(5):
    req = urllib.request.Request("http://korenet-api/api/v1/beneficiaries", data=payload, headers=headers)
    try:
        r2 = urllib.request.urlopen(req)
        d = json.loads(r2.read())
        print(f"Call {i+1}: 200 id={d.get(\"beneficiary_id\")}")
    except urllib.error.HTTPError as e:
        print(f"Call {i+1}: ERROR {e.code} {e.read()[:200]}")

