# -*- coding: utf-8 -*-
"""全局配置。兼容 Python 3.8，不依赖任何第三方库。"""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 路径
DATABASE = os.path.join(BASE_DIR, 'instance', 'sentiment.db')
SCHEMA_FILE = os.path.join(BASE_DIR, 'schema.sql')
EXPORT_DIR = os.path.join(BASE_DIR, 'exports')
SAMPLE_CSV = os.path.join(BASE_DIR, 'data', 'sample_comments.csv')

# Flask
SECRET_KEY = 'sentiment-review-system-2026-course-project'
HOST = '127.0.0.1'
PORT = 5000

# 业务参数
MAX_TEXT_LENGTH = 2000          # 单条评论最大长度
POS_THRESHOLD = 0.62            # 正向分 >= 0.62 判为正面
NEG_THRESHOLD = 0.38            # 正向分 <= 0.38 判为负面
TOP_K = 10                      # 每条评论提取的关键词数量
BATCH_MAX_ROWS = 1000           # 单次批量导入上限
DEFAULT_ADMIN = 'admin'
DEFAULT_PASSWORD = '123456'

# 模型权重：SnowNLP 与情感词典的融合比例
W_SNOWNLP = 0.55
W_LEXICON = 0.45
