import requests, json, sys
url='http://127.0.0.1:8000/api/stock?code=600519'
try:
    r=requests.get(url, timeout=10)
    print('status', r.status_code)
    print(r.text[:500])
except Exception as e:
    print('error', e)
