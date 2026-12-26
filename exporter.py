# -*- coding: utf-8 -*-
"""导出模块：CSV 明细 + Word 分析报告 + 离线 HTML 图表报告。"""
import os
import csv
import json
import datetime
import config


def _new_path(prefix, ext):
    os.makedirs(config.EXPORT_DIR, exist_ok=True)
    stamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    name = '%s_%s.%s' % (prefix, stamp, ext)
    return os.path.join(config.EXPORT_DIR, name), name


def export_csv(rows):
    """导出评论明细。utf-8-sig 保证 Excel 打开不乱码。"""
    path, name = _new_path('情感分析明细', 'csv')
    headers = ['序号', '评论内容', '来源', '情感倾向', '正向分', '置信度', '关键词', '分析时间']
    with open(path, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(headers)
        for i, r in enumerate(rows, 1):
            w.writerow([
                i,
                r.get('content', ''),
                r.get('source', ''),
                r.get('sentiment', ''),
                r.get('score', ''),
                r.get('confidence', ''),
                r.get('keywords', ''),
                r.get('created_at', ''),
            ])
    return {'path': path, 'filename': name, 'rows': len(rows)}


def _bar(percent, width=24):
    filled = int(round(percent / 100.0 * width))
    return '\u2588' * filled + '\u2591' * (width - filled)


def export_docx(stats, rows):
    """Word 分析报告；python-docx 未安装时返回 None，由调用方降级到 HTML。"""
    try:
        from docx import Document
        from docx.shared import Pt
    except Exception:
        return None

    doc = Document()
    doc.add_heading('智能文本情感分析评论系统 · 数据分析报告', 0)
    p = doc.add_paragraph('生成时间：%s' % stats.get('generated_at', ''))
    p.add_run('    样本总量：%d 条' % stats.get('total', 0))
    doc.add_paragraph('模型版本：%s' % stats.get('model_version', 'SnowNLP+Lexicon-v1.0'))

    doc.add_heading('一、总体结论', level=1)
    counts = stats.get('counts', {})
    total = max(1, stats.get('total', 0))
    dominant = max(counts, key=counts.get) if counts else '暂无数据'
    doc.add_paragraph(
        '本次共分析评论 %d 条，平均置信度 %.2f%%。其中占比最高的情感倾向为「%s」。'
        % (total, stats.get('avg_confidence', 0) * 100, dominant)
    )
    t = doc.add_table(rows=1, cols=4)
    t.style = 'Light Grid Accent 1'
    for i, h in enumerate(['情感倾向', '数量', '占比', '分布']):
        t.rows[0].cells[i].text = h
    for label in ['正面', '中性', '负面']:
        c = counts.get(label, 0)
        pct = c * 100.0 / total
        cells = t.add_row().cells
        cells[0].text = label
        cells[1].text = str(c)
        cells[2].text = '%.1f%%' % pct
        cells[3].text = _bar(pct, 16)

    doc.add_heading('二、高频关键词 Top-15', level=1)
    kw = stats.get('top_keywords', [])[:15]
    if kw:
        t2 = doc.add_table(rows=1, cols=3)
        t2.style = 'Light Grid Accent 1'
        for i, h in enumerate(['排名', '关键词', '出现次数']):
            t2.rows[0].cells[i].text = h
        for i, item in enumerate(kw, 1):
            cells = t2.add_row().cells
            cells[0].text = str(i)
            cells[1].text = str(item.get('word', ''))
            cells[2].text = str(item.get('count', ''))
    else:
        doc.add_paragraph('暂无关键词数据。')

    doc.add_heading('三、按日期情感趋势', level=1)
    trend = stats.get('trend', [])
    if trend:
        t3 = doc.add_table(rows=1, cols=5)
        t3.style = 'Light Grid Accent 1'
        for i, h in enumerate(['日期', '总数', '正面', '中性', '负面']):
            t3.rows[0].cells[i].text = h
        for item in trend:
            cells = t3.add_row().cells
            for i, k in enumerate(['date', 'total', 'positive', 'neutral', 'negative']):
                cells[i].text = str(item.get(k, ''))
    else:
        doc.add_paragraph('暂无趋势数据。')

    doc.add_heading('四、典型评论示例', level=1)
    for label in ['正面', '中性', '负面']:
        doc.add_heading(label + '评论', level=2)
        picked = [r for r in rows if r.get('sentiment') == label][:3]
        if not picked:
            doc.add_paragraph('（无）')
        for r in picked:
            para = doc.add_paragraph()
            para.add_run('［置信度 %.1f%%］' % (float(r.get('confidence', 0)) * 100)).bold = True
            para.add_run(' ' + str(r.get('content', ''))[:120])

    doc.add_heading('五、方法说明', level=1)
    doc.add_paragraph(
        '系统采用 SnowNLP 情感模型与自定义情感词典双通道加权融合，'
        '引入否定词与程度副词规则修正，输出正面 / 中性 / 负面三分类及置信度；'
        '关键词由 jieba TF-IDF 算法提取。全部计算在本地完成，无需联网。'
    )
    doc.add_paragraph('判定阈值：正向分 ≥ %.2f 为正面，≤ %.2f 为负面，其余为中性。'
                      % (config.POS_THRESHOLD, config.NEG_THRESHOLD))

    path, name = _new_path('情感分析报告', 'docx')
    doc.save(path)
    return {'path': path, 'filename': name, 'format': 'docx'}


HTML_TEMPLATE = '''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>情感分析报告</title>
<link rel="stylesheet" href="../static/vendor/bootstrap.min.css">
<script src="../static/vendor/echarts.min.js"></script>
<style>body{padding:32px;background:#f7f8fc}.card{margin-bottom:20px}.chart{height:320px}</style>
</head><body class="container">
<h2 class="mb-2">智能文本情感分析评论系统 · 数据分析报告</h2>
<p class="text-muted">生成时间：__TIME__ ｜ 样本量：__TOTAL__ 条 ｜ 平均置信度：__CONF__%</p>
<div class="row"><div class="col-md-6"><div class="card p-3"><h5>情感占比</h5><div id="pie" class="chart"></div></div></div>
<div class="col-md-6"><div class="card p-3"><h5>置信度分布</h5><div id="bar" class="chart"></div></div></div></div>
<div class="card p-3"><h5>情感趋势</h5><div id="line" class="chart"></div></div>
<div class="card p-3"><h5>高频关键词</h5><div id="kw" class="chart"></div></div>
<div class="card p-3"><h5>评论明细（前 30 条）</h5>
<table class="table table-sm table-striped"><thead><tr><th>#</th><th>评论内容</th><th>倾向</th><th>置信度</th></tr></thead><tbody>__ROWS__</tbody></table></div>
<script>
var S = __DATA__;
var C = {'正面':'#2f9e6e','中性':'#e9a23b','负面':'#e05a52'};
var pie = echarts.init(document.getElementById('pie'));
pie.setOption({tooltip:{trigger:'item'},series:[{type:'pie',radius:'65%',data:S.pie,itemStyle:{color:function(p){return C[p.name]||'#888'}},label:{formatter:'{b}: {c} ({d}%)'}}]});
var bar = echarts.init(document.getElementById('bar'));
bar.setOption({tooltip:{},xAxis:{type:'category',data:S.bins.map(function(x){return x.label})},yAxis:{type:'value'},series:[{type:'bar',data:S.bins.map(function(x){return x.count}),itemStyle:{color:'#5b7cfa'}}]});
var line = echarts.init(document.getElementById('line'));
line.setOption({tooltip:{trigger:'axis'},legend:{data:['正面','中性','负面']},xAxis:{type:'category',data:S.trend.map(function(x){return x.date})},yAxis:{type:'value'},series:['positive','neutral','negative'].map(function(k,i){return {name:['正面','中性','负面'][i],type:'line',smooth:true,data:S.trend.map(function(x){return x[k]}),itemStyle:{color:C[['正面','中性','负面'][i]]}}})});
var kw = echarts.init(document.getElementById('kw'));
kw.setOption({tooltip:{},xAxis:{type:'category',data:S.top_keywords.slice(0,15).map(function(x){return x.word}),axisLabel:{rotate:30}},yAxis:{type:'value'},series:[{type:'bar',data:S.top_keywords.slice(0,15).map(function(x){return x.count}),itemStyle:{color:'#7c6cf0'}}]});
</script></body></html>'''


def export_html(stats, rows):
    """自包含 HTML 报告，引用本地 static/vendor，断网也能出图。"""
    counts = stats.get('counts', {})
    payload = {
        'pie': [{'name': k, 'value': counts.get(k, 0)} for k in ['正面', '中性', '负面']],
        'bins': stats.get('conf_bins', []),
        'trend': stats.get('trend', []),
        'top_keywords': stats.get('top_keywords', [])[:15],
    }
    trs = []
    for i, r in enumerate(rows[:30], 1):
        trs.append('<tr><td>%d</td><td>%s</td><td>%s</td><td>%.1f%%</td></tr>' % (
            i,
            str(r.get('content', '')).replace('<', '&lt;')[:100],
            r.get('sentiment', ''),
            float(r.get('confidence', 0)) * 100,
        ))
    html = (HTML_TEMPLATE
            .replace('__TIME__', stats.get('generated_at', ''))
            .replace('__TOTAL__', str(stats.get('total', 0)))
            .replace('__CONF__', '%.1f' % (stats.get('avg_confidence', 0) * 100))
            .replace('__DATA__', json.dumps(payload, ensure_ascii=False))
            .replace('__ROWS__', ''.join(trs)))
    path, name = _new_path('情感分析报告', 'html')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(html)
    return {'path': path, 'filename': name, 'format': 'html'}
