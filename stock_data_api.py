#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import requests
import json
import time
import re
from typing import Dict, List, Optional
import urllib.parse
import sys

# 设置标准输出编码为UTF-8
sys.stdout.reconfigure(encoding='utf-8')


def _log_kline_raw(source: str, url: str, status_code: int, data):
    """调试用：打印 K 线接口原始返回（类型、长度、前几条样本）。"""
    print(f"[K线调试] 来源: {source} | URL: {url} | HTTP: {status_code}")
    print(f"[K线调试] 返回类型: {type(data).__name__}")
    if isinstance(data, list):
        print(f"[K线调试] 列表长度: {len(data)}")
        if data:
            print(f"[K线调试] 首条类型: {type(data[0]).__name__}")
            print(f"[K线调试] 首条内容: {data[0]}")
            if len(data) > 1:
                print(f"[K线调试] 末条内容: {data[-1]}")
    elif isinstance(data, dict):
        print(f"[K线调试] 字典键: {list(data.keys())}")
        if "__ERROR" in data or "__ERRORMSG" in data:
            print(f"[K线调试] 接口报错: __ERROR={data.get('__ERROR')}, __ERRORMSG={data.get('__ERRORMSG')!r}")
        for k, v in list(data.items())[:5]:
            print(f"[K线调试]   {k}: type={type(v).__name__}, len={len(v) if hasattr(v, '__len__') else 'N/A'}")
            if isinstance(v, list) and v:
                print(f"[K线调试]     首条: {v[0]}")
    else:
        print(f"[K线调试] 原始内容: {data}")
    print("[K线调试] ---")


class StockDataAPI:
    def __init__(self):
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
            'Accept': '*/*',
            'Accept-Encoding': 'gzip, deflate, br',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8'
        }
        self.session = requests.Session()
        self.session.headers.update(self.headers)

    def get_sina_stock_realtime(self, stock_codes: List[str]) -> List[Dict]:
        """
        获取新浪股票实时数据
        支持A股、B股等
        """
        # 处理股票代码格式
        processed_codes = []
        for code in stock_codes:
            if code.startswith('us') or code.startswith('US'):
                code = code.replace('us', 'gb_').replace('US', 'gb_')
            processed_codes.append(code.lower())
        
        codes_str = ','.join(processed_codes)
        url = f"http://hq.sinajs.cn/rn={int(time.time())}&list={codes_str}"
        
        try:
            response = self.session.get(url, headers={
                'Host': 'hq.sinajs.cn',
                'Referer': 'https://finance.sina.com.cn/'
            })
            # 处理GB18030编码
            response.encoding = 'gb18030'
            data = response.text
            
            results = []
            lines = data.strip().split('\n')
            for line in lines:
                if '=' in line and '"' in line:
                    try:
                        # 解析新浪数据格式
                        stock_info = self._parse_sina_stock_data(line)
                        if stock_info:
                            results.append(stock_info)
                    except Exception as e:
                        print(f"解析股票数据出错: {e}")
                        continue
            return results
        except Exception as e:
            print(f"获取新浪股票数据失败: {e}")
            return []

    def get_tx_stock_realtime(self, stock_codes: List[str]) -> List[Dict]:
        """
        获取腾讯股票实时数据
        主要用于港股
        """
        # 处理港股代码格式
        processed_codes = []
        for code in stock_codes:
            if code.lower().startswith('hk'):
                processed_codes.append('r_' + code.lower())
            else:
                processed_codes.append(code.lower())
        
        codes_str = ','.join(processed_codes)
        url = f"http://qt.gtimg.cn/?_={int(time.time())}&q={codes_str}"
        
        try:
            response = self.session.get(url, headers={
                'Host': 'qt.gtimg.cn',
                'Referer': 'https://gu.qq.com/'
            })
            response.encoding = 'gb18030'
            data = response.text
            
            results = []
            lines = data.strip().split(';')
            for line in lines:
                if line.strip() and '=' in line:
                    try:
                        stock_info = self._parse_tx_stock_data(line)
                        if stock_info:
                            results.append(stock_info)
                    except Exception as e:
                        print(f"解析腾讯股票数据出错: {e}")
                        continue
            return results
        except Exception as e:
            print(f"获取腾讯股票数据失败: {e}")
            return []

    def _parse_sina_stock_data(self, data_line: str) -> Optional[Dict]:
        """解析新浪股票数据"""
        try:
            # 提取股票代码和数据
            match = re.match(r'var hq_str_([a-zA-Z0-9_]+)="(.*)"', data_line.strip())
            if not match:
                return None
            
            stock_code = match.group(1)
            data_parts = match.group(2).split(',')
            
            if len(data_parts) < 32:
                return None
            
            # 沪深股票数据格式解析
            stock_info = {
                '股票代码': stock_code,
                '股票名称': data_parts[0],
                '今日开盘价': data_parts[1],
                '昨日收盘价': data_parts[2],
                '当前价格': data_parts[3],
                '今日最高价': data_parts[4],
                '今日最低价': data_parts[5],
                '竞买价': data_parts[6],
                '竞卖价': data_parts[7],
                '成交的股票数': data_parts[8],
                '成交金额': data_parts[9],
                '买一申报': data_parts[10],
                '买一报价': data_parts[11],
                '日期': data_parts[30],
                '时间': data_parts[31]
            }
            return stock_info
        except Exception as e:
            print(f"解析新浪数据错误: {e}")
            return None

    def _parse_tx_stock_data(self, data_line: str) -> Optional[Dict]:
        """解析腾讯股票数据"""
        try:
            if '=' not in data_line:
                return None
            
            parts = data_line.split('=')
            if len(parts) < 2:
                return None
            
            # 提取股票代码
            var_part = parts[0].strip()
            if 'v_r_' in var_part:
                stock_code = var_part.replace('var ', '').replace('v_r_', '')
            elif 'v_' in var_part:
                stock_code = var_part.replace('var ', '').replace('v_', '')
            else:
                stock_code = var_part.replace('var ', '')
            
            # 清理数据字符串
            data_str = parts[1].strip().strip('"').strip(';')
            data_parts = data_str.split('~')
            
            if len(data_parts) < 35:
                return None
            
            stock_info = {
                '股票代码': stock_code,
                '股票名称': data_parts[1],
                '当前价格': data_parts[3],
                '昨日收盘价': data_parts[4],
                '今日开盘价': data_parts[5],
                '今日最高价': data_parts[33],
                '今日最低价': data_parts[34],
                '日期': '',
                '时间': ''
            }
            
            # 解析时间
            time_part = data_parts[30] if len(data_parts) > 30 else ''
            if '/' in time_part:
                time_parts = time_part.split()
                if len(time_parts) >= 2:
                    stock_info['日期'] = time_parts[0].replace('/', '-')
                    stock_info['时间'] = time_parts[1]
            else:
                time_str = data_parts[29] if len(data_parts) > 29 else ''
                if len(time_str) >= 14:
                    stock_info['日期'] = f"{time_str[0:4]}-{time_str[4:6]}-{time_str[6:8]}"
                    stock_info['时间'] = f"{time_str[8:10]}:{time_str[10:12]}:{time_str[12:14]}"
            
            return stock_info
        except Exception as e:
            print(f"解析腾讯数据错误: {e}")
            return None

    def search_stock_list(self, keyword: str) -> List[Dict]:
        """
        搜索股票列表
        """
        # 这里可以实现通过网络爬虫或API搜索股票的功能
        # 示例：模拟搜索结果
        print(f"搜索股票关键词: {keyword}")
        # 实际实现中这里会调用具体的搜索API或网页爬虫
        # 模拟返回数据
        return [
            {
                'ts_code': '000001.SZ',
                'symbol': '000001',
                'name': '平安银行',
                'market': 'SZ'
            },
            {
                'ts_code': '600000.SH',
                'symbol': '600000',
                'name': '浦发银行',
                'market': 'SH'
            }
        ]

    def get_kline_data(self, stock_code: str, scale: str = '5', datalen: int = 10) -> List[Dict]:
        """
        获取K线数据
        scale: K线周期 ('5'=5分钟, '15'=15分钟, '30'=30分钟, '60'=60分钟, 'day'=日线)
        datalen: 数据长度
        """
        url = f"http://quotes.sina.cn/cn/api/json_v2.php/CN_MarketDataService.getKLineData?symbol={stock_code}&scale={scale}&ma=yes&datalen={datalen}"
        
        try:
            response = self.session.get(url, headers={
                'Host': 'quotes.sina.cn',
                'Referer': 'https://finance.sina.com.cn/'
            })
            data = response.json()
            # 调试：打印原始返回
            _log_kline_raw("quotes.sina.cn", url, response.status_code, data)
            if isinstance(data, list):
                return data
            if isinstance(data, dict):
                for key in ("data", "result", "list", "kline"):
                    if isinstance(data.get(key), list):
                        return data[key]
            return []
        except Exception as e:
            print(f"获取K线数据失败: {e}")
            return []

    def get_kline_data_fallback(self, stock_code: str, scale: str = "day", datalen: int = 120) -> List[Dict]:
        """备用 K 线接口：money.finance.sina.com.cn，当主接口无数据时使用。"""
        url = f"http://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData?symbol={stock_code}&scale={scale}&ma=no&datalen={datalen}"
        try:
            response = self.session.get(url, headers={
                "Host": "money.finance.sina.com.cn",
                "Referer": "https://finance.sina.com.cn/",
            })
            data = response.json()
            _log_kline_raw("money.finance.sina.com.cn", url, response.status_code, data)
            if isinstance(data, list):
                return data
            if isinstance(data, dict):
                for key in ("data", "result", "list", "kline"):
                    if isinstance(data.get(key), list):
                        return data[key]
            return []
        except Exception as e:
            print(f"备用K线接口失败: {e}")
            return []

    def get_minute_data(self, stock_code: str) -> tuple[List[Dict], str]:
        """
        获取分时数据
        返回(分时数据列表, 日期)
        """
        # 处理美股代码
        if stock_code.lower().startswith('gb_'):
            query_code = stock_code.replace('gb_', 'us').upper() + '.OQ'
            url = f"https://web.ifzq.gtimg.cn/appstock/app/UsMinute/query?code={query_code}"
        else:
            url = f"https://web.ifzq.gtimg.cn/appstock/app/minute/query?code={stock_code}"
        
        try:
            response = self.session.get(url, headers={
                'Host': 'web.ifzq.gtimg.cn'
            })
            data = response.json()
            
            if data.get('code') == 0 and 'data' in data:
                stock_data = data['data'].get(stock_code, {})
                if stock_data and 'data' in stock_data:
                    minute_data = stock_data['data'].get('data', [])
                    date = stock_data['data'].get('date', '')
                    
                    results = []
                    for item in minute_data:
                        item_parts = item.split()
                        if len(item_parts) >= 3:
                            results.append({
                                'time': f"{item_parts[0][0:2]}:{item_parts[0][2:4]}",
                                'price': float(item_parts[1]),
                                'volume': float(item_parts[2]),
                                'amount': float(item_parts[3]) if len(item_parts) >= 4 else 0
                            })
                    return results, date
            return [], ''
        except Exception as e:
            print(f"获取分时数据失败: {e}")
            return [], ''

def main():
    """主函数示例"""
    api = StockDataAPI()
    
    print("=== 股票信息获取工具 ===")
    
    # 分析森源电气(002358)股票
    print("分析森源电气(002358)股票:")
    sina_stocks = ['sz002358']  # 森源电气
    sina_data = api.get_sina_stock_realtime(sina_stocks)
    if sina_data:
        for stock in sina_data:
            print(f"  股票名称: {stock.get('股票名称', 'N/A')}")
            print(f"  当前价格: {stock.get('当前价格', 'N/A')}")
            print(f"  今日开盘价: {stock.get('今日开盘价', 'N/A')}")
            print(f"  昨日收盘价: {stock.get('昨日收盘价', 'N/A')}")
            print(f"  今日最高价: {stock.get('今日最高价', 'N/A')}")
            print(f"  今日最低价: {stock.get('今日最低价', 'N/A')}")
            print(f"  成交的股票数: {stock.get('成交的股票数', 'N/A')}")
            print(f"  成交金额: {stock.get('成交金额', 'N/A')}")
            
            # 计算涨跌幅
            try:
                current_price = float(stock.get('当前价格', 0))
                pre_close_price = float(stock.get('昨日收盘价', 0))
                if pre_close_price != 0:
                    change_percent = (current_price - pre_close_price) / pre_close_price * 100
                    print(f"  涨跌幅: {change_percent:.2f}%")
            except:
                print("  涨跌幅: 无法计算")
            print()
            
            # 今日波动分析
            try:
                open_price = float(stock.get('今日开盘价', 0))
                high_price = float(stock.get('今日最高价', 0))
                low_price = float(stock.get('今日最低价', 0))
                pre_close = float(stock.get('昨日收盘价', 0))
                
                if pre_close != 0:
                    # 今日振幅
                    if low_price != 0:
                        amplitude = (high_price - low_price) / low_price * 100
                        print(f"  今日振幅: {amplitude:.2f}%")
                    
                    # 与开盘价比较
                    if open_price != 0:
                        change_from_open = (current_price - open_price) / open_price * 100
                        print(f"  相比开盘价变化: {change_from_open:+.2f}%")
                        
                    # 与昨日收盘价比较
                    change_from_pre_close = (current_price - pre_close) / pre_close * 100
                    print(f"  相比昨日收盘价变化: {change_from_pre_close:+.2f}%")
                    
                    # 判断强弱
                    if current_price > open_price:
                        print("  今日走势: 走强")
                    elif current_price < open_price:
                        print("  今日走势: 走弱")
                    else:
                        print("  今日走势: 平稳")
            except Exception as e:
                print(f"  今日波动分析: 无法计算 ({e})")
    else:
        print("  未能获取到森源电气的实时数据")
        print()
    
    # 获取森源电气的分时数据
    print("森源电气分时数据:")
    minute_data, date = api.get_minute_data('sz002358')
    print(f"  日期: {date}")
    print(f"  获取到 {len(minute_data)} 条分时数据")
    if minute_data:
        print("  最近10条分时数据:")
        for data in minute_data[-10:]:  # 显示最后10条
            print(f"  时间: {data['time']}, 价格: {data['price']}, 成交量: {data['volume']}")
        
        # 分析趋势
        if len(minute_data) >= 2:
            # 计算最近的价格变化趋势
            recent_prices = [data['price'] for data in minute_data[-10:]]  # 最近10个点的价格
            price_change = recent_prices[-1] - recent_prices[0]
            price_change_percent = (price_change / recent_prices[0]) * 100 if recent_prices[0] != 0 else 0
            
            print(f"\n  最近趋势分析:")
            print(f"  最近10个时间点价格从 {recent_prices[0]} 变化到 {recent_prices[-1]}")
            print(f"  变化幅度: {price_change:+.2f} ({price_change_percent:+.2f}%)")
            
            # 判断短期趋势
            if price_change > 0:
                print("  短期趋势: 上涨")
            elif price_change < 0:
                print("  短期趋势: 下跌")
            else:
                print("  短期趋势: 震荡")
            
            # 分析成交量趋势
            recent_volumes = [data['volume'] for data in minute_data[-10:]]  # 最近10个点的成交量
            avg_volume = sum(recent_volumes) / len(recent_volumes)
            latest_volume = recent_volumes[-1]
            
            print(f"  最新成交量: {latest_volume}")
            print(f"  平均成交量: {avg_volume:.0f}")
            
            if latest_volume > avg_volume * 1.2:
                print("  成交量: 放大")
            elif latest_volume < avg_volume * 0.8:
                print("  成交量: 缩小")
            else:
                print("  成交量: 正常")
            
            # 与昨日收盘价比较
            try:
                pre_close_price = float(sina_data[0].get('昨日收盘价', 0)) if sina_data else 0
                current_price = recent_prices[-1]
                if pre_close_price != 0:
                    change_from_pre_close = (current_price - pre_close_price) / pre_close_price * 100
                    print(f"\n  与昨日收盘价比较:")
                    print(f"  昨日收盘价: {pre_close_price}")
                    print(f"  当前价格: {current_price}")
                    print(f"  相比昨日收盘价变化: {change_from_pre_close:+.2f}%")
                    
                    # 整体趋势判断
                    if change_from_pre_close > 0:
                        print("  整体趋势: 相比昨日上涨")
                    elif change_from_pre_close < 0:
                        print("  整体趋势: 相比昨日下跌")
                    else:
                        print("  整体趋势: 与昨日持平")
            except:
                print("  无法与昨日收盘价比较")

if __name__ == "__main__":
    main()