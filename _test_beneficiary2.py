import urllib.request, json

login_data = json.dumps({"username":"admin","password":"NotMyCircu$_NotMyMonkey$"}).encode()
r = urllib.request.urlopen(urllib.request.Request("http://korenet-api/api/v1/auth/login", data=login_data, headers={"Content-Type":"application/json"}))
token = json.loads(r.read())["access_token"]

payload = json.dumps({"name":"Test2 User","account_number":"TEST999","bic":"TESTBIC2","bank_name":"Test Bank"}).encode()
headers = {"Content-Type":"application/json","Authorization":"Bearer "+token}

# Call 1
req = urllib.request.Request("http://korenet-api/api/v1/beneficiaries", data=payload, headers=headers)
try:
    r2 = urllib.request.urlopen(req)
    print("Call1 Status:", r2.status)
except urllib.error.HTTPError as e:
    print("Call1 Error:", e.code, e.read()[:200])

# Call 2 (same payload - duplicate)
req2 = urllib.request.Request("http://korenet-api/api/v1/beneficiaries", data=payload, headers=headers)
try:
    r3 = urllib.request.urlopen(req2)
    print("Call2 Status:", r3.status)
except urllib.error.HTTPError as e:
    print("Call2 Error:", e.code, e.read()[:200])

