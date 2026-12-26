/* 公共工具：接口请求、提示、格式化 */
(function () {
  'use strict';

  window.SR = {};

  SR.api = async function (url, opts) {
    opts = opts || {};
    var init = { method: opts.method || 'GET', headers: {}, credentials: 'same-origin' };
    if (opts.json) {
      init.headers['Content-Type'] = 'application/json';
      init.body = JSON.stringify(opts.json);
    }
    if (opts.form) { init.body = opts.form; }
    var resp = await fetch(url, init);
    var data;
    try { data = await resp.json(); }
    catch (e) { throw new Error('响应格式异常（可能是登录已失效，请重新登录）'); }
    if (!resp.ok || data.ok === false) {
      throw new Error(data.error || ('请求失败：HTTP ' + resp.status));
    }
    return data;
  };

  SR.toast = function (msg, type) {
    var box = document.getElementById('toast');
    if (!box) { return; }
    var el = document.createElement('div');
    el.className = 'toast-item ' + (type || '');
    el.textContent = msg;
    box.appendChild(el);
    setTimeout(function () { el.remove(); }, 3200);
  };

  SR.esc = function (s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  };

  SR.badge = function (s) {
    return '<span class="badge ' + SR.esc(s) + '">' + SR.esc(s) + '</span>';
  };

  SR.pct = function (x) { return (Number(x || 0) * 100).toFixed(1) + '%'; };

  SR.color = function (s) {
    if (s === '正面') { return '#2f9e6e'; }
    if (s === '负面') { return '#e05a52'; }
    return '#e9a23b';
  };

  SR.download = function (url) {
    var a = document.createElement('a');
    a.href = url;
    a.style.display = 'none';
    document.body.appendChild(a);
    a.click();
    a.remove();
  };

  SR.trim = function (s, n) {
    s = String(s || '');
    return s.length > n ? s.slice(0, n) + '…' : s;
  };

  SR.loading = function (btn, on, text) {
    if (!btn) { return; }
    if (on) {
      btn.dataset.old = btn.innerHTML;
      btn.disabled = true;
      btn.innerHTML = text || '处理中…';
    } else {
      btn.disabled = false;
      btn.innerHTML = btn.dataset.old || btn.innerHTML;
    }
  };
})();
