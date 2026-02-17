import requests, json, sys
url='http://127.0.0.1:8000/api/stock/cninfo?code=600519'
try:
    r=requests.get(url, timeout=10)
    print('status', r.status_code)
    print('len', len(r.text))
    # print first 200 chars
    print(r.text[:200])
except Exception as e:
    print('error', e)
