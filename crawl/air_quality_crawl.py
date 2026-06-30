import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

import requests
import time
import random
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

class AirQualityCrawler:
    def __init__(self):
        self.db = DatabaseOperator()
        self.db.init_tables()
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Referer": "http://www.tianqihoubao.com/aqi/",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Content-Type": "application/x-www-form-urlencoded"
        }
        self.fail_times = 0
        self.base_url = "http://www.tianqihoubao.com/aqi/{city}-{year}{month}.html"

    def exponential_backoff(self):
        base = random.uniform(2, 5)
        wait_time = base ** self.fail_times + base
        print(f"请求失败，指数退避等待 {wait_time:.1f} 秒后重试...")
        time.sleep(wait_time)

    def parse_aqi_page(self, html, city_name):
        """解析空气质量月度页面，适配真实10列表格结构"""
        soup = BeautifulSoup(html, "html.parser")
        tables = soup.find_all("table")
        if not tables:
            return []

        target_table = tables[0]
        rows = target_table.find_all("tr")
        if len(rows) <= 1:
            return []

        data_list = []
        # 第0行是表头，从第1行开始是数据
        for row in rows[1:]:
            cells = row.find_all(["td", "th"])
            if len(cells) < 10:
                continue
            try:
                # 按真实列顺序提取：0日期 1AQI 2质量等级 3排名(跳过) 4PM2.5 5PM10 6NO2 7SO2 8CO 9O3
                date = cells[0].get_text(strip=True)
                aqi = int(cells[1].get_text(strip=True))
                quality_level = cells[2].get_text(strip=True)
                pm25 = float(cells[4].get_text(strip=True))
                pm10 = float(cells[5].get_text(strip=True))
                no2 = float(cells[6].get_text(strip=True))
                so2 = float(cells[7].get_text(strip=True))
                co = float(cells[8].get_text(strip=True))
                o3 = float(cells[9].get_text(strip=True))

                data_list.append({
                    "city": city_name,
                    "date": date,
                    "aqi": aqi,
                    "quality_level": quality_level,
                    "pm2_5": pm25,
                    "pm10": pm10,
                    "so2": so2,
                    "no2": no2,
                    "co": co,
                    "o3": o3
                })
            except (ValueError, IndexError):
                continue
        return data_list

    def crawl_city_month(self, city_name, city_pinyin, year, month):
        month_str = f"{month:02d}"
        url = self.base_url.format(city=city_pinyin, year=year, month=month_str)
        post_data = {"city": city_pinyin, "month": f"{year}{month_str}"}

        try:
            # 用 Session 保持会话，先 GET 拿 Cookie 再 POST，更贴合浏览器行为
            session = requests.Session()
            session.headers.update(self.headers)

            # 先访问一次查询页，获取 Cookie
            session.get(url, timeout=15)
            # 再提交表单
            resp = session.post(url, data=post_data, timeout=15)
            resp.encoding = resp.apparent_encoding
            resp.raise_for_status()

            # ========== 调试打印 ==========
            soup = BeautifulSoup(resp.text, "html.parser")
            all_tables = soup.find_all("table")
            print(f"\n🔍 调试信息：")
            print(f"请求URL: {url}")
            print(f"响应状态码: {resp.status_code}")
            print(f"页面总长度: {len(resp.text)} 字符")
            print(f"页面内表格总数: {len(all_tables)}")
            # 打印 body 前500字，看有没有数据关键词
            body_text = soup.body.get_text(strip=True)[:500]
            print(f"页面正文预览：{body_text}")
            # ==============================

            data_list = self.parse_aqi_page(resp.text, city_name)
            for item in data_list:
                self.db.insert_record("air_quality", item)

            self.fail_times = 0
            print(f"✅ {city_name} {year}年{month_str}月 爬取完成，共 {len(data_list)} 条")
            time.sleep(random.uniform(2, 4))
            return True

        except Exception as e:
            print(f"❌ {city_name} {year}年{month}月 爬取失败: {str(e)[:80]}")
            self.fail_times += 1
            self.exponential_backoff()
            return False

    def crawl_range(self, start_year=2022, end_year=2024):
        total = len(ZHEJIANG_CITIES) * (end_year - start_year + 1) * 12
        current = 0

        for city_name, city_pinyin in ZHEJIANG_CITIES.items():
            print(f"\n===== 开始爬取 {city_name} 数据 =====")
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

        print("\n🎉 空气质量数据爬取完成，已存入数据库")

if __name__ == "__main__":
    crawler = AirQualityCrawler()
    # 爬取2023-2024两年浙江省11市数据
    crawler.crawl_range(start_year=2023, end_year=2024)