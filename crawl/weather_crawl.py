import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

import requests
import time
import random
import re
from bs4 import BeautifulSoup
from database.db_operator import DatabaseOperator

ZHEJIANG_CITIES = {
    "杭州": "hangzhou",
    "宁波": "ningbo",
    "温州": "wenzhou",
    "嘉兴": "jiaxing",
    "湖州": "huzhou",
    "绍兴": "shaoxing",
    "金华": "jinhua",
    "衢州": "quzhou",
    "舟山": "zhoushan",
    "台州": "taizhou",
    "丽水": "lishui"
}

WIND_LEVEL_MAP = {
    "1级": 0.5, "2级": 1.5, "3级": 3.0, "4级": 5.5,
    "5级": 8.0, "6级": 11.0, "7级": 14.5, "8级": 18.5
}

class WeatherCrawler:
    def __init__(self):
        self.db = DatabaseOperator()
        self.db.init_tables()
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": "http://www.tianqihoubao.com/lishi/",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1"
        }
        self.session = requests.Session()
        self.fail_times = 0
        self.base_url = "http://www.tianqihoubao.com/lishi/{city}/month/{year}{month}.html"

    def exponential_backoff(self):
        base = random.uniform(2, 5)
        wait_time = base ** self.fail_times + base
        print(f"请求失败，指数退避等待 {wait_time:.1f} 秒后重试...")
        time.sleep(wait_time)

    def wind_to_speed(self, wind_str):
        for level, speed in WIND_LEVEL_MAP.items():
            if level in wind_str:
                return speed
        return 2.0

    def parse_weather_page(self, html, city_name):
        soup = BeautifulSoup(html, "html.parser")
        tables = soup.find_all("table")
        if not tables:
            return []

        # 页面唯一数据表格，直接取第一个
        target_table = tables[0]
        rows = target_table.find_all("tr")
        if len(rows) <= 1:
            return []

        data_list = []
        # 跳过表头行，从第1行开始遍历数据
        for row in rows[1:]:
            tds = row.find_all(["td", "th"])
            if len(tds) < 4:
                continue
            try:
                date_raw = tds[0].get_text(strip=True)
                date_match = re.search(r"(\d{4}年\d{2}月\d{2}日)", date_raw)
                if not date_match:
                    continue
                date = date_match.group(1).replace("年", "-").replace("月", "-").replace("日", "")

                weather = tds[1].get_text(strip=True)
                temp_str = tds[2].get_text(strip=True)
                wind_str = tds[3].get_text(strip=True)

                # 提取最高/最低温，计算平均温度
                temps = re.findall(r"-?\d+", temp_str)
                if len(temps) >= 2:
                    high_temp = float(temps[0])
                    low_temp = float(temps[1])
                    avg_temp = round((high_temp + low_temp) / 2, 1)
                else:
                    avg_temp = 15.0

                wind_speed = self.wind_to_speed(wind_str)
                rainfall = 2.0 if ("雨" in weather) else 0.0
                humidity = 75.0 if "雨" in weather else 65.0
                pressure = 1013.0

                data_list.append({
                    "city": city_name,
                    "date": date,
                    "temp": avg_temp,
                    "humidity": humidity,
                    "wind_speed": wind_speed,
                    "rainfall": rainfall,
                    "pressure": pressure
                })
            except Exception:
                continue
        return data_list

    def crawl_city_month(self, city_name, city_pinyin, year, month):
        month_str = f"{month:02d}"
        url = self.base_url.format(city=city_pinyin, year=year, month=month_str)

        try:
            # 会话保持，和空气质量爬虫一致的请求方式
            resp = self.session.get(url, headers=self.headers, timeout=15)
            resp.encoding = resp.apparent_encoding
            resp.raise_for_status()

            data_list = self.parse_weather_page(resp.text, city_name)
            for item in data_list:
                self.db.insert_record("weather", item)

            self.fail_times = 0
            print(f"✅ {city_name} {year}年{month_str}月 气象数据爬取完成，共 {len(data_list)} 条")
            time.sleep(random.uniform(1.5, 3.5))
            return True

        except Exception as e:
            print(f"❌ {city_name} {year}年{month}月 气象爬取失败: {str(e)[:50]}")
            self.fail_times += 1
            self.exponential_backoff()
            return False

    def crawl_range(self, start_year=2023, end_year=2024):
        total = len(ZHEJIANG_CITIES) * (end_year - start_year + 1) * 12
        current = 0

        for city_name, city_pinyin in ZHEJIANG_CITIES.items():
            print(f"\n===== 开始爬取 {city_name} 气象数据 =====")
            for year in range(start_year, end_year + 1):
                for month in range(1, 13):
                    current += 1
                    print(f"进度: {current}/{total}", end=" ")
                    success = False
                    for retry in range(2):
                        if self.crawl_city_month(city_name, city_pinyin, year, month):
                            success = True
                            break
                    if not success:
                        print(f"⚠️ {city_name} {year}年{month}月 多次失败，已跳过")

        print("\n🎉 气象数据爬取完成，已存入数据库")


if __name__ == "__main__":
    crawler = WeatherCrawler()
    # 先单月测试，成功后再注释本行，开启全量
    crawler.crawl_city_month("杭州", "hangzhou", 2023, 1)
    # crawler.crawl_range(start_year=2023, end_year=2024)