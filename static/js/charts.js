/* 图表模块：优先使用本地 ECharts；未加载时自动降级为纯 CSS/SVG 绘制
   所有资源均来自 static/vendor，断网也能正常出图 */
(function () {
  'use strict';
  var instances = {};
  var COLORS = { '正面': '#2f9e6e', '中性': '#e9a23b', '负面': '#e05a52' };

  function hasEcharts() { return typeof window.echarts !== 'undefined'; }

  function chart(id) {
    var el = document.getElementById(id);
    if (!el) { return null; }
    if (hasEcharts()) {
      if (instances[id]) { instances[id].dispose(); }
      instances[id] = window.echarts.init(el);
      return instances[id];
    }
    return null;
  }

  function fallbackHTML(el, html) { el.innerHTML = html; }

  var C = {};

  C.pie = function (id, data) {
    var el = document.getElementById(id);
    if (!el) { return; }
    var total = data.reduce(function (a, b) { return a + Number(b.value || 0); }, 0);
    if (hasEcharts()) {
      var c = chart(id);
      c.setOption({
        tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
        legend: { bottom: 0, textStyle: { color: '#7b849c' } },
        series: [{
          type: 'pie', radius: ['42%', '68%'], center: ['50%', '46%'],
          avoidLabelOverlap: true,
          label: { formatter: '{b}\n{d}%' },
          itemStyle: { color: function (p) { return COLORS[p.name] || '#8a94a6'; } },
          data: data
        }]
      });
      return;
    }
    if (!total) { fallbackHTML(el, '<p class="muted small">暂无数据</p>'); return; }
    var acc = 0, stops = [];
    data.forEach(function (d) {
      var from = acc / total * 100;
      acc += Number(d.value || 0);
      var to = acc / total * 100;
      stops.push((COLORS[d.name] || '#8a94a6') + ' ' + from + '% ' + to + '%');
    });
    var legend = data.map(function (d) {
      return '<span class="small" style="margin-right:14px"><i class="dot" style="background:' +
        (COLORS[d.name] || '#8a94a6') + '"></i>' + d.name + ' ' + d.value + '</span>';
    }).join('');
    fallbackHTML(el,
      '<div style="display:grid;place-items:center;height:230px"><div style="width:190px;height:190px;border-radius:50%;background:conic-gradient(' +
      stops.join(',') + ');display:grid;place-items:center"><div style="width:96px;height:96px;border-radius:50%;background:#fff;display:grid;place-items:center;font-weight:700">' +
      total + ' 条</div></div></div><div style="text-align:center">' + legend + '</div>');
  };

  C.bar = function (id, labels, values, color) {
    var el = document.getElementById(id);
    if (!el) { return; }
    color = color || '#4b63d2';
    if (hasEcharts()) {
      chart(id).setOption({
        tooltip: { trigger: 'axis' },
        grid: { left: 48, right: 18, top: 20, bottom: 34 },
        xAxis: { type: 'category', data: labels, axisLabel: { color: '#7b849c', fontSize: 11 } },
        yAxis: { type: 'value', minInterval: 1, axisLabel: { color: '#7b849c' } },
        series: [{ type: 'bar', data: values, barMaxWidth: 42,
          itemStyle: { color: color, borderRadius: [5, 5, 0, 0] } }]
      });
      return;
    }
    var max = Math.max.apply(null, values.concat([1]));
    var bars = labels.map(function (lb, i) {
      var h = Math.round(Number(values[i]) / max * 180);
      return '<div style="flex:1;text-align:center"><div style="height:180px;display:flex;align-items:flex-end;justify-content:center">' +
        '<div title="' + values[i] + '" style="width:60%;height:' + h + 'px;background:' + color +
        ';border-radius:5px 5px 0 0"></div></div><div class="small muted" style="margin-top:6px">' + lb + '</div>' +
        '<div class="small"><b>' + values[i] + '</b></div></div>';
    }).join('');
    fallbackHTML(el, '<div style="display:flex;gap:8px">' + bars + '</div>');
  };

  C.line = function (id, labels, series) {
    var el = document.getElementById(id);
    if (!el) { return; }
    if (hasEcharts()) {
      chart(id).setOption({
        tooltip: { trigger: 'axis' },
        legend: { bottom: 0, textStyle: { color: '#7b849c' } },
        grid: { left: 44, right: 18, top: 22, bottom: 44 },
        xAxis: { type: 'category', boundaryGap: false, data: labels, axisLabel: { color: '#7b849c', fontSize: 11 } },
        yAxis: { type: 'value', minInterval: 1, axisLabel: { color: '#7b849c' } },
        series: series.map(function (s) {
          return { name: s.name, type: 'line', smooth: true, data: s.data,
            itemStyle: { color: s.color }, areaStyle: { opacity: 0.06 } };
        })
      });
      return;
    }
    var W = 560, H = 210, P = 34;
    var all = [];
    series.forEach(function (s) { all = all.concat(s.data.map(Number)); });
    var max = Math.max.apply(null, all.concat([1]));
    var step = labels.length > 1 ? (W - P * 2) / (labels.length - 1) : 0;
    var paths = series.map(function (s) {
      var pts = s.data.map(function (v, i) {
        return (P + i * step) + ',' + (H - P - Number(v) / max * (H - P * 2));
      }).join(' ');
      return '<polyline fill="none" stroke="' + s.color + '" stroke-width="2.5" points="' + pts + '"/>';
    }).join('');
    var xticks = labels.map(function (lb, i) {
      return '<text x="' + (P + i * step) + '" y="' + (H - 8) +
        '" font-size="10" fill="#7b849c" text-anchor="middle">' + lb.slice(5) + '</text>';
    }).join('');
    var legend = series.map(function (s) {
      return '<span class="small" style="margin-right:12px"><i class="dot" style="background:' + s.color + '"></i>' + s.name + '</span>';
    }).join('');
    fallbackHTML(el, '<svg viewBox="0 0 ' + W + ' ' + H + '" style="width:100%;height:230px">' +
      '<line x1="' + P + '" y1="' + (H - P) + '" x2="' + (W - P) + '" y2="' + (H - P) +
      '" stroke="#e6e9f2"/>' + paths + xticks + '</svg><div style="text-align:center">' + legend + '</div>');
  };

  C.cloud = function (id, words) {
    var el = document.getElementById(id);
    if (!el) { return; }
    if (!words.length) { fallbackHTML(el, '<p class="muted small">暂无关键词数据</p>'); return; }
    var max = Number(words[0].count || words[0].weight || 1) || 1;
    var palette = ['#4b63d2', '#2f9e6e', '#e9a23b', '#e05a52', '#7c6cf0', '#3d8fb5'];
    var html = words.slice(0, 30).map(function (w, i) {
      var v = Number(w.count || w.weight || 1);
      var size = 14 + Math.round(v / max * 26);
      var color = palette[i % palette.length];
      return '<span title="出现 ' + (w.count || 0) + ' 次" style="font-size:' + size + 'px;color:' +
        color + ';font-weight:600">' + window.SR.esc(w.word) + '</span>';
    }).join('');
    fallbackHTML(el, '<div class="cloud">' + html + '</div>');
  };

  C.resize = function () {
    Object.keys(instances).forEach(function (k) { instances[k].resize(); });
  };

  window.SRCharts = C;
  window.addEventListener('resize', C.resize);
})();
