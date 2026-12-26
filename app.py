# -*- coding: utf-8 -*-
"""智能文本情感分析评论系统 · Flask 主程序

启动：python app.py  →  http://127.0.0.1:5000
兼容 Python 3.8 / Flask 3.0.0
"""
import os
import io
import csv
import json
import datetime
import traceback
from collections import Counter

from flask import (Flask, render_template, request, redirect, url_for,
                   session, jsonify, send_file)

import config
import database
import analyzer
import exporter

app = Flask(__name__)
app.secret_key = config.SECRET_KEY
app.config['MAX_CONTENT_LENGTH'] = 8 * 1024 * 1024

OPEN_ENDPOINTS = ('static', 'login', 'register', 'api_health', 'favicon')


@app.before_request
def guard():
    """除登录注册与健康检查外，全部页面需要登录。"""
    if request.endpoint in OPEN_ENDPOINTS:
        return None
    if not session.get('user_id'):
        if request.path.startswith('/api/'):
            return jsonify({'ok': False, 'error': '请先登录'}), 401
        return redirect(url_for('login', next=request.path))
    return None


@app.context_processor
def inject_globals():
    vendor = os.path.join(config.BASE_DIR, 'static', 'vendor')
    return {
        'current_user': {
            'id': session.get('user_id'),
            'username': session.get('username'),
            'role': session.get('role'),
        },
        'has_bootstrap': os.path.exists(os.path.join(vendor, 'bootstrap.min.css')),
        'has_echarts': os.path.exists(os.path.join(vendor, 'echarts.min.js')),
        'project_name': '智能文本情感分析评论系统',
    }


def ok(data=None, **kwargs):
    payload = {'ok': True}
    if data is not None:
        payload['data'] = data
    payload.update(kwargs)
    return jsonify(payload)


def fail(msg, code=400):
    return jsonify({'ok': False, 'error': msg}), code


# ------------------------------------------------------------------ 数据写入
def _insert_one(conn, user_id, text, source, batch_id=None, created_at=None):
    """在给定连接内写入一条评论及其分析结果、关键词。"""
    res = analyzer.analyze(text)
    created_at = created_at or database.now()
    cur = conn.execute(
        'INSERT INTO comments (user_id, content, source, batch_id, created_at) VALUES (?, ?, ?, ?, ?)',
        (user_id, res['text'], source, batch_id, created_at))
    comment_id = cur.lastrowid
    cur = conn.execute(
        '''INSERT INTO results
           (comment_id, sentiment, score, confidence, prob_positive,
            prob_neutral, prob_negative, model_version, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''',
        (comment_id, res['sentiment'], res['score'], res['confidence'],
         res['prob_positive'], res['prob_neutral'], res['prob_negative'],
         res['model_version'], created_at))
    result_id = cur.lastrowid
    for rank_no, (word, weight) in enumerate(res['keywords'], 1):
        conn.execute(
            'INSERT INTO keywords (result_id, word, weight, rank_no) VALUES (?, ?, ?, ?)',
            (result_id, word, weight, rank_no))
    res.update({'comment_id': comment_id, 'source': source, 'created_at': created_at})
    return res


def save_single(user_id, text, source='单条输入'):
    conn = database.get_conn()
    try:
        res = _insert_one(conn, user_id, text, source)
        conn.commit()
        return res
    finally:
        conn.close()


def save_batch(user_id, texts, batch_name, source='CSV批量导入'):
    """一个事务内写入整批，避免上千次连接开销。"""
    conn = database.get_conn()
    try:
        created_at = database.now()
        cur = conn.execute(
            'INSERT INTO reports (batch_name, user_id, created_at) VALUES (?, ?, ?)',
            (batch_name, user_id, created_at))
        batch_id = cur.lastrowid
        results = []
        for t in texts:
            if not (t or '').strip():
                continue
            results.append(_insert_one(conn, user_id, t.strip(), source,
                                       batch_id=batch_id, created_at=created_at))
        counts = Counter(r['sentiment'] for r in results)
        avg_conf = (sum(r['confidence'] for r in results) / len(results)) if results else 0
        conn.execute(
            '''UPDATE reports SET total=?, positive=?, neutral=?, negative=?, avg_confidence=?
               WHERE id=?''',
            (len(results), counts.get('正面', 0), counts.get('中性', 0),
             counts.get('负面', 0), round(avg_conf, 4), batch_id))
        conn.commit()
        return {
            'batch_id': batch_id, 'batch_name': batch_name,
            'total': len(results), 'counts': dict(counts),
            'avg_confidence': round(avg_conf, 4),
            'preview': results[:50],
        }
    finally:
        conn.close()


# ------------------------------------------------------------------ 统计
def build_stats():
    rows = list_result_rows(limit=100000)
    counts = Counter(r['sentiment'] for r in rows)
    total = len(rows)
    bins_def = [(0.0, 0.65, '0.55-0.65'), (0.65, 0.75, '0.65-0.75'),
                (0.75, 0.85, '0.75-0.85'), (0.85, 0.95, '0.85-0.95'),
                (0.95, 1.01, '0.95-1.00')]
    conf_bins = []
    for lo, hi, label in bins_def:
        conf_bins.append({'label': label,
                          'count': sum(1 for r in rows if lo <= float(r['confidence']) < hi)})

    by_date = {}
    for r in rows:
        d = str(r['created_at'])[:10]
        if d not in by_date:
            by_date[d] = {'positive': 0, 'neutral': 0, 'negative': 0}
        key = {'正面': 'positive', '中性': 'neutral', '负面': 'negative'}.get(r['sentiment'])
        if key:
            by_date[d][key] += 1
    trend = []
    for d in sorted(by_date.keys())[-7:]:
        item = {'date': d}
        item.update(by_date[d])
        item['total'] = sum(by_date[d].values())
        trend.append(item)

    top_keywords = database.query(
        '''SELECT word, COUNT(*) AS count, ROUND(AVG(weight), 4) AS avg_weight
           FROM keywords GROUP BY word ORDER BY count DESC, avg_weight DESC LIMIT 20''')
    latest = database.query_one('SELECT model_version FROM results ORDER BY id DESC LIMIT 1')
    avg_conf = (sum(float(r['confidence']) for r in rows) / total) if total else 0
    avg_score = (sum(float(r['score']) for r in rows) / total) if total else 0
    return {
        'total': total,
        'counts': {'正面': counts.get('正面', 0), '中性': counts.get('中性', 0),
                   '负面': counts.get('负面', 0)},
        'avg_confidence': round(avg_conf, 4),
        'avg_score': round(avg_score, 4),
        'conf_bins': conf_bins,
        'trend': trend,
        'top_keywords': top_keywords,
        'model_version': latest['model_version'] if latest else 'SnowNLP+Lexicon-v1.0',
        'recent': rows[:8],
        'generated_at': database.now(),
    }


def list_result_rows(sentiment=None, keyword=None, limit=200, offset=0):
    sql = '''SELECT c.id AS comment_id, c.content, c.source, c.created_at,
                    r.sentiment, r.score, r.confidence, r.model_version,
                    (SELECT GROUP_CONCAT(word, '、') FROM keywords
                     WHERE result_id = r.id) AS keywords
             FROM results r JOIN comments c ON c.id = r.comment_id
             WHERE 1 = 1'''
    params = []
    if sentiment in ('正面', '中性', '负面'):
        sql += ' AND r.sentiment = ?'
        params.append(sentiment)
    if keyword:
        sql += ' AND (c.content LIKE ? OR c.id IN (SELECT comment_id FROM results WHERE id IN (SELECT result_id FROM keywords WHERE word LIKE ?)))'
        params.extend(['%' + keyword + '%', '%' + keyword + '%'])
    sql += ' ORDER BY r.id DESC LIMIT ? OFFSET ?'
    params.extend([limit, offset])
    return database.query(sql, tuple(params))


# ------------------------------------------------------------------ 基础页面
@app.route('/sample.csv')
def sample_csv():
    """批量导入页的示例数据下载。"""
    return send_file(config.SAMPLE_CSV, as_attachment=True,
                     download_name='示例评论数据.csv', mimetype='text/csv; charset=utf-8')


@app.route('/api/health')
def api_health():
    return ok({
        'service': '智能文本情感分析评论系统',
        'engine': analyzer.engine_status(),
        'database': os.path.exists(config.DATABASE),
    })


@app.route('/favicon.ico')
def favicon():
    return '', 204


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        if session.get('user_id'):
            return redirect(url_for('index'))
        return render_template('login.html')
    data = request.get_json(silent=True) or request.form.to_dict()
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    row = database.query_one('SELECT * FROM users WHERE username = ?', (username,))
    if not row or not database.verify_password(username, password, row['password_hash']):
        return fail('用户名或密码错误', 401)
    if not row['status']:
        return fail('该账号已被停用，请联系管理员', 403)
    session['user_id'] = row['id']
    session['username'] = row['username']
    session['role'] = row['role']
    return ok(redirect='/', role=row['role'])


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'GET':
        return render_template('register.html')
    data = request.get_json(silent=True) or request.form.to_dict()
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    if len(username) < 2 or len(username) > 30:
        return fail('用户名长度需为 2~30 个字符')
    if len(password) < 6:
        return fail('密码至少 6 位')
    if database.query_one('SELECT id FROM users WHERE username = ?', (username,)):
        return fail('该用户名已存在')
    database.execute(
        'INSERT INTO users (username, password_hash, role, created_at) VALUES (?, ?, ?, ?)',
        (username, database.hash_password(username, password), 'user', database.now()))
    return ok(message='注册成功，请登录')


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


@app.route('/')
def index():
    stats = build_stats()
    batches = database.query('SELECT * FROM reports ORDER BY id DESC LIMIT 5')
    return render_template('index.html', stats=stats, batches=batches,
                           engine=analyzer.engine_status())


@app.route('/analyze')
def analyze_page():
    return render_template('analyze.html')


@app.route('/api/analyze', methods=['POST'])
def api_analyze():
    data = request.get_json(silent=True) or request.form.to_dict()
    text = data.get('text') or ''
    if not text.strip():
        return fail('评论内容不能为空')
    if len(text) > config.MAX_TEXT_LENGTH:
        return fail('评论长度不能超过 %d 字' % config.MAX_TEXT_LENGTH)
    try:
        res = save_single(session['user_id'], text, data.get('source') or '单条输入')
        return ok(res)
    except ValueError as e:
        return fail(str(e))
    except Exception as e:
        traceback.print_exc()
        return fail('分析失败：%s' % e, 500)


@app.route('/batch')
def batch_page():
    return render_template('batch.html')


def parse_upload(file_storage):
    """解析 CSV / TXT / XLSX，返回评论文本列表。"""
    filename = (file_storage.filename or '').lower()
    raw = file_storage.read()
    if filename.endswith('.xlsx') or filename.endswith('.xls'):
        try:
            import openpyxl
            wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
            ws = wb.active
            matrix = [list(r) for r in ws.iter_rows(values_only=True)]
        except Exception:
            raise ValueError('读取 Excel 需要 openpyxl，请把表格另存为 CSV 后上传')
        if not matrix:
            return []
        header = [str(x or '').strip() for x in matrix[0]]
        idx = next((i for i, h in enumerate(header)
                    if h in ('content', '评论', '评论内容', '文本', '评论文本', 'text')), None)
        rows = matrix[1:] if idx is not None else matrix
        col = idx if idx is not None else 0
        return [str(r[col]).strip() for r in rows
                if len(r) > col and r[col] is not None and str(r[col]).strip()]

    text = None
    for enc in ('utf-8-sig', 'utf-8', 'gbk', 'gb18030'):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise ValueError('文件编码无法识别，请另存为 UTF-8 编码的 CSV')

    if filename.endswith('.csv'):
        reader = csv.reader(io.StringIO(text))
        rows = [r for r in reader if any(c.strip() for c in r)]
        if not rows:
            return []
        header = [c.strip() for c in rows[0]]
        idx = next((i for i, h in enumerate(header)
                    if h in ('content', '评论', '评论内容', '文本', '评论文本', 'text')), None)
        body = rows[1:] if idx is not None else rows
        col = idx if idx is not None else 0
        return [r[col].strip() for r in body if len(r) > col and r[col].strip()]
    return [line.strip() for line in text.splitlines() if line.strip()]


@app.route('/api/batch', methods=['POST'])
def api_batch():
    try:
        texts = []
        batch_name = (request.form.get('batch_name') or '').strip()
        if 'file' in request.files and request.files['file'].filename:
            f = request.files['file']
            texts = parse_upload(f)
            batch_name = batch_name or os.path.splitext(f.filename)[0]
        else:
            data = request.get_json(silent=True) or {}
            raw = data.get('texts') or data.get('text') or ''
            if isinstance(raw, list):
                texts = [str(x) for x in raw]
            else:
                texts = [x.strip() for x in str(raw).splitlines() if x.strip()]
            batch_name = batch_name or data.get('batch_name') or '手工粘贴批次'
        texts = [t for t in texts if t and t.strip()][:config.BATCH_MAX_ROWS]
        if not texts:
            return fail('没有读取到有效评论，请检查文件内容')
        batch_name = batch_name or ('批量批次 ' + database.now())
        result = save_batch(session['user_id'], texts, batch_name, 'CSV批量导入')
        return ok(result)
    except ValueError as e:
        return fail(str(e))
    except Exception as e:
        traceback.print_exc()
        return fail('批量分析失败：%s' % e, 500)


@app.route('/dashboard')
def dashboard():
    return render_template('dashboard.html', stats=build_stats())


@app.route('/api/stats')
def api_stats():
    return ok(build_stats())


@app.route('/history')
def history():
    return render_template('history.html', stats=build_stats())


@app.route('/api/comments')
def api_comments():
    sentiment = request.args.get('sentiment')
    keyword = request.args.get('keyword')
    limit = min(int(request.args.get('limit', 100)), 1000)
    offset = int(request.args.get('offset', 0))
    rows = list_result_rows(sentiment, keyword, limit, offset)
    total = database.query_one('SELECT COUNT(*) AS n FROM results')['n']
    return ok(rows, total=total, limit=limit, offset=offset)


@app.route('/api/comment/<int:comment_id>', methods=['DELETE'])
def api_delete_comment(comment_id):
    if session.get('role') != 'admin':
        return fail('仅管理员可删除评论', 403)
    database.execute('DELETE FROM comments WHERE id = ?', (comment_id,))
    return ok(message='已删除')


@app.route('/api/export/csv')
def api_export_csv():
    rows = list_result_rows(request.args.get('sentiment'), request.args.get('keyword'),
                            limit=100000)
    if not rows:
        return fail('暂无可导出的数据')
    info = exporter.export_csv(rows)
    return send_file(info['path'], as_attachment=True, download_name=info['filename'],
                     mimetype='text/csv; charset=utf-8')


@app.route('/api/export/report')
def api_export_report():
    stats = build_stats()
    if stats['total'] == 0:
        return fail('暂无可导出的数据')
    rows = list_result_rows(limit=100000)
    fmt = request.args.get('format', 'docx')
    info = None
    if fmt != 'html':
        info = exporter.export_docx(stats, rows)
    if info is None:
        info = exporter.export_html(stats, rows)
    batch = database.query('SELECT id FROM reports ORDER BY id DESC LIMIT 1')
    if batch:
        database.execute('UPDATE reports SET export_path = ? WHERE id = ?',
                         (info['filename'], batch[0]['id']))
    return send_file(info['path'], as_attachment=True, download_name=info['filename'])


# ------------------------------------------------------------------ 后台管理
@app.route('/admin')
def admin():
    if session.get('role') != 'admin':
        return redirect(url_for('index'))
    return render_template('admin.html', engine=analyzer.engine_status())


@app.route('/api/admin/overview')
def api_admin_overview():
    if session.get('role') != 'admin':
        return fail('无权访问', 403)
    tables = {}
    for t in ('users', 'comments', 'results', 'keywords', 'reports', 'sentiment_lexicon'):
        tables[t] = database.query_one('SELECT COUNT(*) AS n FROM ' + t)['n']
    return ok({'tables': tables, 'engine': analyzer.engine_status(),
               'database_path': config.DATABASE})


@app.route('/api/admin/users', methods=['GET', 'POST'])
def api_admin_users():
    if session.get('role') != 'admin':
        return fail('无权访问', 403)
    if request.method == 'GET':
        return ok(database.query(
            'SELECT id, username, role, status, created_at FROM users ORDER BY id'))
    data = request.get_json(silent=True) or {}
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    if len(username) < 2 or len(password) < 6:
        return fail('用户名至少 2 位、密码至少 6 位')
    if database.query_one('SELECT id FROM users WHERE username = ?', (username,)):
        return fail('用户名已存在')
    database.execute(
        'INSERT INTO users (username, password_hash, role, created_at) VALUES (?, ?, ?, ?)',
        (username, database.hash_password(username, password),
         data.get('role', 'user'), database.now()))
    return ok(message='用户已创建')


@app.route('/api/admin/user/<int:user_id>', methods=['POST', 'DELETE'])
def api_admin_user(user_id):
    if session.get('role') != 'admin':
        return fail('无权访问', 403)
    if user_id == session.get('user_id'):
        return fail('不能操作当前登录账号')
    if request.method == 'DELETE':
        database.execute('DELETE FROM users WHERE id = ?', (user_id,))
        return ok(message='用户已删除')
    data = request.get_json(silent=True) or {}
    if 'status' in data:
        database.execute('UPDATE users SET status = ? WHERE id = ?',
                         (1 if data['status'] else 0, user_id))
    if 'role' in data and data['role'] in ('user', 'admin'):
        database.execute('UPDATE users SET role = ? WHERE id = ?', (data['role'], user_id))
    return ok(message='已更新')


@app.route('/api/admin/lexicon', methods=['GET', 'POST'])
def api_admin_lexicon():
    if session.get('role') != 'admin':
        return fail('无权访问', 403)
    if request.method == 'GET':
        return ok(database.query('SELECT * FROM sentiment_lexicon ORDER BY id DESC'))
    data = request.get_json(silent=True) or {}
    word = (data.get('word') or '').strip()
    polarity = int(data.get('polarity', 1))
    weight = float(data.get('weight', 1.0))
    if not word or polarity not in (1, -1) or not (0.1 <= weight <= 3.0):
        return fail('参数不合法：词语不能为空，倾向为 1/-1，权重 0.1~3.0')
    try:
        database.execute(
            'INSERT INTO sentiment_lexicon (word, polarity, weight, source) VALUES (?, ?, ?, ?)',
            (word, polarity, weight, '后台自定义'))
    except Exception:
        return fail('该词语已存在于词典中')
    return ok(message='词典已更新，后续分析立即生效')


@app.route('/api/admin/lexicon/<int:lex_id>', methods=['DELETE'])
def api_admin_lexicon_delete(lex_id):
    if session.get('role') != 'admin':
        return fail('无权访问', 403)
    database.execute('DELETE FROM sentiment_lexicon WHERE id = ?', (lex_id,))
    return ok(message='已删除')


@app.route('/api/admin/clear-data', methods=['POST'])
def api_admin_clear_data():
    """清空分析数据，保留用户账号与自定义词典。"""
    if session.get('role') != 'admin':
        return fail('无权访问', 403)
    database.executescript(
        'DELETE FROM keywords; DELETE FROM results; DELETE FROM comments; DELETE FROM reports;')
    return ok(message='分析数据已清空，用户与词典保留')


@app.errorhandler(404)
def not_found(e):
    if request.path.startswith('/api/'):
        return fail('接口不存在', 404)
    return render_template('login.html'), 404


@app.errorhandler(500)
def server_error(e):
    traceback.print_exc()
    if request.path.startswith('/api/'):
        return fail('服务器内部错误', 500)
    return '服务器内部错误，请查看控制台日志', 500


if __name__ == '__main__':
    database.init_db()
    os.makedirs(config.EXPORT_DIR, exist_ok=True)
    print('=' * 62)
    print('  智能文本情感分析评论系统')
    print('  运行环境：Python %s' % __import__('sys').version.split()[0])
    print('  推理引擎：%s' % analyzer.engine_status()['version'])
    print('  访问地址：http://%s:%d' % (config.HOST, config.PORT))
    print('  默认账号：%s / %s' % (config.DEFAULT_ADMIN, config.DEFAULT_PASSWORD))
    print('=' * 62)
    app.run(host=config.HOST, port=config.PORT, debug=False, threaded=True)
