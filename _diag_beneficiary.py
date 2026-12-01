import urllib.request, json, traceback

try:
    login_data = json.dumps({"username":"admin","password":"NotMyCircu$_NotMyMonkey$"}).encode()
    r = urllib.request.urlopen(urllib.request.Request("http://korenet-api/api/v1/auth/login", data=login_data, headers={"Content-Type":"application/json"}))
    token = json.loads(r.read())["access_token"]
    print("Login OK, token:", token[:30])
except Exception as ex:
    print("Login FAILED:", ex)
    traceback.print_exc()
    exit(1)

payload = json.dumps({"name":"DiagUser","account_number":"DIAG001","bic":"DIAGBIC","bank_name":"Diag Bank"}).encode()
headers = {"Content-Type":"application/json","Authorization":"Bearer "+token}
req = urllib.request.Request("http://korenet-api/api/v1/beneficiaries", data=payload, headers=headers)
try:
    r2 = urllib.request.urlopen(req)
    print("Call1 Status:", r2.status, r2.read()[:200])
except urllib.error.HTTPError as e:
    body = e.read()
    print("Call1 HTTPError:", e.code, body[:500])
except Exception as ex:
    print("Call1 Exception:", ex)
    traceback.print_exc()

