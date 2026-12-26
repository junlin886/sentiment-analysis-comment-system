# -*- coding: utf-8 -*-
"""数据库初始化与演示数据灌入。

用法：
  python init_db.py            初始化并灌入示例评论（已有数据则跳过）
  python init_db.py --reset    清空数据库后重新初始化并灌入示例
  python init_db.py --empty    只建表，不灌数据
"""
import os
import sys
import csv
import datetime

import config
import database
import analyzer
import app as webapp


def reset():
    if os.path.exists(config.DATABASE):
        os.remove(config.DATABASE)
        print('已删除旧数据库：%s' % config.DATABASE)
    database.init_db()
    print('已重新建表并写入默认账号。')


def seed_demo():
    """把示例评论按过去 7 天分散写入，让趋势图一打开就有数据。"""
    conn = database.get_conn()
    try:
        used = conn.execute('SELECT COUNT(*) FROM results').fetchone()[0]
        if used:
            print('数据库已有 %d 条分析结果，跳过示例数据灌入。' % used)
            return
        if not os.path.exists(config.SAMPLE_CSV):
            print('未找到示例文件：%s' % config.SAMPLE_CSV)
            return
        with open(config.SAMPLE_CSV, 'r', encoding='utf-8-sig') as f:
            rows = [r for r in csv.DictReader(f) if (r.get('content') or '').strip()]
        admin = conn.execute('SELECT id FROM users WHERE username = ?',
                             (config.DEFAULT_ADMIN,)).fetchone()
        user_id = admin[0] if admin else None
        now = datetime.datetime.now()
        batch_id = conn.execute(
            'INSERT INTO reports (batch_name, user_id, created_at) VALUES (?, ?, ?)',
            ('演示数据-商品评论样本', user_id, database.now())).lastrowid

        counts = {'正面': 0, '中性': 0, '负面': 0}
        conf_sum = 0.0
        for i, row in enumerate(rows):
            day = now - datetime.timedelta(days=6 - (i % 7))
            created = day.replace(hour=9 + (i % 10), minute=(i * 7) % 60,
                                  second=(i * 13) % 60).strftime('%Y-%m-%d %H:%M:%S')
            res = webapp._insert_one(conn, user_id, row['content'],
                                     row.get('source') or '商品评论', batch_id, created)
            counts[res['sentiment']] += 1
            conf_sum += res['confidence']
        total = len(rows)
        conn.execute(
            '''UPDATE reports SET total=?, positive=?, neutral=?, negative=?, avg_confidence=?
               WHERE id=?''',
            (total, counts['正面'], counts['中性'], counts['负面'],
             round(conf_sum / total, 4) if total else 0, batch_id))
        conn.commit()
        print('已灌入 %d 条示例评论，分布：正面 %d / 中性 %d / 负面 %d'
              % (total, counts['正面'], counts['中性'], counts['负面']))
    finally:
        conn.close()


def main():
    args = set(sys.argv[1:])
    if '--reset' in args:
        reset()
    else:
        database.init_db()
        print('数据库就绪：%s' % config.DATABASE)
    if '--empty' not in args:
        seed_demo()
    print('推理引擎：%s' % analyzer.engine_status())


if __name__ == '__main__':
    main()
