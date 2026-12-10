import urllib.request, json

login_data = json.dumps({'username':'admin','password':'NotMyCircu$_NotMyMonkey$'}).encode()
r = urllib.request.urlopen(urllib.request.Request('http://korenet-api/api/v1/auth/login', data=login_data, headers={'Content-Type':'application/json'}))
token = json.loads(r.read())['access_token']

payload = json.dumps({'name':'Test User','account_number':'TEST123','bic':'TESTBIC','bank_name':'Test Bank'}).encode()
req = urllib.request.Request('http://korenet-api/api/v1/beneficiaries', data=payload, headers={'Content-Type':'application/json','Authorization':'Bearer '+token})
try:
    r2 = urllib.request.urlopen(req)
    print('Status:', r2.status)
    print('Body:', r2.read()[:150])
except urllib.error.HTTPError as e:
    print('Error:', e.code, e.read()[:300])
