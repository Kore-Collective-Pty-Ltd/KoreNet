import base64, subprocess, re
ns,name,key='default','smartcontract-secrets','PRIVATE_KEY'
jp='{.data.'+key.replace('.', '\\.')+'}'
out=subprocess.check_output(['kubectl','get','secret',name,'-n',ns,'-o',f'jsonpath={jp}']).decode().strip()
raw=base64.b64decode(out)
text=raw.decode(errors='ignore').strip()
print('len', len(text))
print('starts_with_0x', text.startswith('0x'))
print('hex_like', bool(re.fullmatch(r'[0-9a-fA-F]+', text)))
print('contains_newline', '\n' in text)
print('looks_json', text.startswith('{') and text.endswith('}'))
print('looks_pem', 'BEGIN' in text and 'KEY' in text)
