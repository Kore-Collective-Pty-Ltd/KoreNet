import urllib.request, urllib.error, json

ids = [
    'NCD-BLKS-20260326-1D2CB96A',
    'NCD-FP-ID1000BNI0045-20260402104540-5F10937A',
]

for ncd_id in ids:
    url = 'http://localhost:8080/api/instruments/' + ncd_id + '/regenerate'
    req = urllib.request.Request(url, data=b'{}', method='POST', headers={'Content-Type':'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            body = json.loads(r.read())
            zf = body.get('zip_filename', '?')
            dc = len(body.get('documents', []))
            print('OK  ' + ncd_id)
            print('    zip: ' + zf)
            print('    docs: ' + str(dc))
    except urllib.error.HTTPError as e:
        body = json.loads(e.read())
        print('ERR ' + ncd_id + ': ' + str(e.code) + ' ' + str(body))
    except Exception as e:
        print('ERR ' + ncd_id + ': ' + str(e))
