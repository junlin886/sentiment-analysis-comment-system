# -*- coding: utf-8 -*-
"""端到端自检：真实拉起 Flask 服务，逐页逐接口验证，最后恢复演示数据。

运行：..\py38env\python.exe tests\e2e_check.py
"""
import os
import sys
import json
import time
import subprocess
import urllib.request
import urllib.error
import urllib.parse
import http.cookiejar

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
BASE = 'http://127.0.0.1:5000'
LOG = os.path.join(ROOT, 'tests', 'e2e_server.log')
RESULTS = []


def ck(name, cond, detail=''):
    good = bool(cond)
    RESULTS.append((name, good, detail))
    print(('  [PASS] ' if good else '  [FAIL] ') + name + (('  ｜ ' + str(detail)) if detail else ''))
    return good


def reset_demo():
    p = subprocess.Popen([PY, 'init_db.py', '--reset'], cwd=ROOT,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = p.communicate()[0].decode('utf-8', 'replace')
    return p.returncode, out


class Client(object):
    def __init__(self):
        jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))

    def req(self, path, data=None, method=None, extra=None):
        headers = dict(extra or {})
        body = None
        if isinstance(data, (dict, list)):
            body = json.dumps(data, ensure_ascii=False).encode('utf-8')
            headers['Content-Type'] = 'application/json'
        elif isinstance(data, bytes):
            body = data
        elif data is not None:
            body = str(data).encode('utf-8')
        url = BASE + urllib.parse.quote(path, safe='/?:=&%+,&;')
        request = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            resp = self.opener.open(request, timeout=40)
            return resp.status, resp.read(), dict(resp.headers)
        except urllib.error.HTTPError as e:
            return e.code, e.read(), dict(e.headers)

    def json(self, path, data=None, method=None, extra=None):
        status, raw, headers = self.req(path, data, method, extra)
        try:
            return status, json.loads(raw.decode('utf-8')), raw, headers
        except Exception:
            return status, None, raw, headers


def multipart_csv():
    boundary = '----WBSelfCheckBoundary'
    csv_text = ('source,content\n'
                '自检数据,服务态度真的很好，非常满意，强烈推荐\n'
                '自检数据,质量很差，客服敷衍，非常失望\n').encode('utf-8')
    parts = []
    parts.append(('--%s\r\nContent-Disposition: form-data; name="batch_name"\r\n\r\n'
                  '端到端自检批次\r\n' % boundary).encode('utf-8'))
    parts.append(('--%s\r\nContent-Disposition: form-data; name="file"; '
                  'filename="selfcheck.csv"\r\nContent-Type: text/csv\r\n\r\n' % boundary).encode('utf-8')
                 + csv_text + b'\r\n')
    parts.append(('--%s--\r\n' % boundary).encode('utf-8'))
    return b''.join(parts), 'multipart/form-data; boundary=' + boundary


def wait_health(client, proc):
    for _ in range(40):
        if proc.poll() is not None:
            return False
        try:
            status, data, _, _ = client.json('/api/health')
            if status == 200 and data and data.get('ok'):
                return data
        except Exception:
            pass
        time.sleep(0.4)
    return False


def main():
    print('=' * 66)
    print('  智能文本情感分析评论系统 · 端到端自检')
    print('  解释器：%s' % PY)
    print('=' * 66)

    print('\n[0] 初始化数据库与演示数据')
    code, out = reset_demo()
    ck('数据库初始化', code == 0, out.strip().splitlines()[-1] if out.strip() else '')

    logf = open(LOG, 'w', encoding='utf-8')
    proc = subprocess.Popen([PY, 'app.py'], cwd=ROOT, stdout=logf,
                            stderr=subprocess.STDOUT)
    client = Client()
    try:
        health = wait_health(client, proc)
        print('\n[1] 服务启动')
        if not ck('Flask 服务启动 /api/health', health is not False,
                  health.get('data', {}).get('engine', {}) if health else '服务未就绪'):
            print('\n服务日志：\n' + open(LOG, encoding='utf-8', errors='replace').read()[-2000:])
            return 1

        print('\n[2] 登录与页面')
        status, data, _, _ = client.json('/login', {'username': 'admin', 'password': '123456'})
        ck('管理员登录', status == 200 and data and data.get('ok'), 'redirect=' + str(data.get('redirect') if data else ''))
        for path, keyword in [('/', '首页概览'), ('/analyze', '单条评论分析'),
                              ('/batch', '批量导入'), ('/dashboard', '可视化看板'),
                              ('/history', '历史记录与导出'), ('/admin', '后台管理'),
                              ('/register', '注册')]:
            s, raw, _ = client.req(path)
            ck('页面 %s' % path, s == 200 and keyword.encode('utf-8') in raw, 'HTTP %d' % s)
        s, raw, _ = client.req('/sample.csv')
        ck('示例 CSV 下载', s == 200 and b'content' in raw, '%d bytes' % len(raw))

        print('\n[2b] 前端静态资源（保证断网可出图）')
        for asset in ['/static/css/style.css', '/static/js/main.js', '/static/js/charts.js',
                      '/static/vendor/bootstrap.min.css', '/static/vendor/bootstrap.bundle.min.js',
                      '/static/vendor/echarts.min.js', '/static/vendor/echarts-wordcloud.min.js']:
            s, raw, _ = client.req(asset)
            ck('资源 ' + asset.rsplit('/', 1)[-1], s == 200 and len(raw) > 100,
               '%d bytes' % len(raw))
        s, raw, _ = client.req('/analyze')
        ck('页面脚本顺序（main.js 先于内联脚本）',
           b'main.js' in raw and raw.find(b'var SAMPLES') > raw.find(b'main.js'), '')
        s, raw, _ = client.req('/dashboard')
        ck('看板图表资源引用完整',
           b'echarts.min.js' in raw and b'charts.js' in raw and b'chartPie' in raw, '')

        print('\n[3] 核心分析接口')
        cases = [
            ('明显好评', '这家店的服务态度真的很好，菜品也很新鲜，下次还会再来！', '正面'),
            ('明显差评', '太差了，等了一个小时才上菜，服务员态度恶劣，再也不来了', '负面'),
            ('中性陈述', '今天下午三点下单，四点到货，包装是白色纸盒', '中性'),
        ]
        for name, text, expect in cases:
            s, d, _, _ = client.json('/api/analyze', {'text': text, 'source': '自检'})
            got = d.get('data', {}).get('sentiment') if d else None
            ck('单条分析-' + name + '→' + expect, s == 200 and got == expect,
               '实际 %s / 置信度 %s' % (got, (d or {}).get('data', {}).get('confidence')))
            if s == 200 and d and d.get('data'):
                r = d['data']
                ck('  结果字段完整（概率/关键词/模型）',
                   all(k in r for k in ('prob_positive', 'prob_neutral', 'prob_negative',
                                        'keywords', 'model_version', 'detail')), '')
        s, d, _, _ = client.json('/api/analyze', {'text': '   '})
        ck('空输入被拦截', s == 400 and d and not d.get('ok'), 'HTTP %d' % s)

        print('\n[4] 批量分析与落库')
        s, d, _, _ = client.json('/api/batch', {
            'texts': ['服务很好，推荐', '太差了，非常失望', '今天下单，明天到货'],
            'batch_name': '自检-粘贴批次'})
        batch = (d or {}).get('data', {})
        ck('JSON 批量分析', s == 200 and batch.get('total') == 3,
           'total=%s / 分布=%s' % (batch.get('total'), batch.get('counts')))
        body, ctype = multipart_csv()
        s, d, _, _ = client.json('/api/batch', body, extra={'Content-Type': ctype})
        up = (d or {}).get('data', {})
        ck('CSV 文件上传批量分析', s == 200 and up.get('total') == 2,
           'total=%s / 错误=%s' % (up.get('total'), d.get('error') if d else ''))
        s, d, _, _ = client.json('/api/stats')
        st = (d or {}).get('data', {})
        ck('统计接口 /api/stats', s == 200 and st.get('total', 0) >= 40,
           '总量=%s / 趋势点=%s / 关键词=%s' %
           (st.get('total'), len(st.get('trend', [])), len(st.get('top_keywords', []))))
        ck('趋势图有跨日期数据', len(st.get('trend', [])) >= 2, '日期数=%d' % len(st.get('trend', [])))
        s, d, _, _ = client.json('/api/comments?limit=10')
        ck('历史明细接口', s == 200 and len((d or {}).get('data', [])) > 0,
           '返回 %d 条 / 库内 %s 条' % (len((d or {}).get('data', [])), (d or {}).get('total')))
        s, d, _, _ = client.json('/api/comments?sentiment=正面&limit=5')
        rows = (d or {}).get('data', [])
        ck('按倾向筛选', s == 200 and all(x['sentiment'] == '正面' for x in rows), '%d 条' % len(rows))

        print('\n[5] 导出功能')
        s, raw, _ = client.req('/api/export/csv')
        ck('CSV 明细导出', s == 200 and '评论内容'.encode('utf-8') in raw, '%d bytes' % len(raw))
        s, raw, _ = client.req('/api/export/report?format=docx')
        ck('Word 分析报告导出', s == 200 and raw[:2] == b'PK', '%d bytes' % len(raw))
        s, raw, _ = client.req('/api/export/report?format=html')
        ck('HTML 图表报告导出', s == 200 and b'echarts' in raw, '%d bytes' % len(raw))

        print('\n[6] 后台管理')
        s, d, _, _ = client.json('/api/admin/overview')
        ck('系统概览', s == 200 and 'tables' in ((d or {}).get('data') or {}), '')
        s, d, _, _ = client.json('/api/admin/users')
        ck('用户列表', s == 200 and len((d or {}).get('data', [])) >= 1, '')
        s, d, _, _ = client.json('/api/admin/lexicon',
                                 {'word': '自检专用好评词', 'polarity': 1, 'weight': 1.5})
        ck('新增自定义情感词', s == 200 and d and d.get('ok'), (d or {}).get('error', ''))
        s, d, _, _ = client.json('/api/admin/lexicon')
        items = (d or {}).get('data', [])
        target = [x for x in items if x['word'] == '自检专用好评词']
        if target:
            s2, d2, _, _ = client.json('/api/admin/lexicon/%d' % target[0]['id'], method='DELETE')
            ck('删除自定义情感词', s2 == 200 and d2 and d2.get('ok'), '')
        else:
            ck('删除自定义情感词', False, '未找到刚添加的词')
        s, d, _, _ = client.json('/api/admin/clear-data', {})
        ck('清空分析数据', s == 200 and d and d.get('ok'), (d or {}).get('message', ''))
        s, d, _, _ = client.json('/api/stats')
        ck('清空后统计归零', (d or {}).get('data', {}).get('total') == 0, '')

        print('\n[7] 注册与未登录拦截')
        s, d, _, _ = client.json('/register', {'username': 'selftest', 'password': 'abc123'})
        ck('新用户注册', s == 200 and d and d.get('ok'), (d or {}).get('error', ''))
        anon = Client()
        s, raw, _ = anon.req('/login')
        ck('未登录可访问登录页', s == 200 and '登录'.encode('utf-8') in raw, 'HTTP %d' % s)
        s, d, _, _ = anon.json('/api/comments')
        ck('未登录访问 API 被拦截', s == 401, 'HTTP %d' % s)
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=8)
            except Exception:
                proc.kill()
        logf.close()
        # 无论自检成功与否，都把数据库恢复成干净的演示数据
        print('\n[8] 恢复干净的演示数据')
        code, out = reset_demo()
        ck('演示数据恢复', code == 0, out.strip().splitlines()[-1] if out.strip() else '')

    passed = sum(1 for _, g, _ in RESULTS if g)
    failed = [n for n, g, _ in RESULTS if not g]
    print('\n' + '=' * 66)
    print('  自检结果：%d / %d 项通过' % (passed, len(RESULTS)))
    if failed:
        print('  失败项：' + '、'.join(failed))
        print('  服务日志：%s' % LOG)
    else:
        print('  全部通过：系统可在本机 Python 3.8 环境正常运行。')
    print('=' * 66)
    return 0 if not failed else 1


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as exc:
        ck('自检脚本本身运行无异常', False, '%s: %s' % (type(exc).__name__, exc))
        print('\n自检中断，演示数据已恢复。服务日志：%s' % LOG)
        sys.exit(1)
