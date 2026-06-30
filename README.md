zj-air-quality-visualization/
├── README.md              # 项目说明文档
├── requirements.txt       # 第三方依赖清单
├── app.py                 # Streamlit主程序入口
├── database/
│   └── db_operator.py     # 数据库操作封装
├── crawl/
│   ├── air_quality_crawl.py   # 空气质量真实数据爬虫
│   └── weather_crawl.py       # 气象真实数据爬虫
├── models/
│   ├── preprocess.py      # 数据预处理模块
│   ├── correlation.py     # 相关性分析模块
│   └── predictor.py       # AQI预测模型
└── assets/                # 可选，存放论文截图