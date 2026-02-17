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

url = f"http://hq.sinajs.cn/rn={int(time.time())}&list=sh603806"

try:
    response = session.get(url, headers={
        'Host': 'hq.sinajs.cn',
        'Referer': 'https://finance.sina.com.cn/'
    })
    # 处理GB18030编码
    response.encoding = 'gb18030'
    print("Status Code:", response.status_code)
    print("Response:", response.text)
except Exception as e:
    print(f"请求失败: {e}")