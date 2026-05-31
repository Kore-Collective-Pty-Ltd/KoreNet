import json
with open(r'C:\Code\KoreNet\KoreNet\_events_korenetprod.txt', encoding='utf-8-sig') as f:
    data = json.load(f)
for item in data['items']:
    r = item.get('reason','')
    if 'Fail' in r or 'Error' in r or 'fail' in r:
        name = item.get('involvedObject',{}).get('name','')
        msg = item.get('message','')[:200]
        print(f"[{r}] {name}: {msg}")
