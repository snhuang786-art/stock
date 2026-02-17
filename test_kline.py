import requests
import time

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
    'Accept': '*/*',
    'Accept-Encoding': 'gzip, deflate, br',
    'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8'
}

session = requests.Session()
session.headers.update(headers)

url = "http://quotes.sina.cn/cn/api/json_v2.php/CN_MarketDataService.getKLineData?symbol=sh603806&scale=day&ma=yes&datalen=30"

try:
    response = session.get(url, headers={
        'Host': 'quotes.sina.cn',
        'Referer': 'https://finance.sina.com.cn/'
    })
    print("Status Code:", response.status_code)
    print("Response JSON:", response.json())
except Exception as e:
    print(f"请求失败: {e}")