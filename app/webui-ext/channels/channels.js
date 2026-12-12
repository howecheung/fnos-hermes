/* Hermes Agent · fnOS 原生面板扩展：消息渠道 + 知识库
 *
 * 加载方式遵循官方 docs/EXTENSIONS.md：manifest.json 声明 channels.js /
 * channels.css，URL 带 ?v=<包版本> 做缓存失效（不再靠文件名后缀）。
 *
 * 面板本身是追加到 <main class="main"> 的 .main-view，只用自己的 class
 * 控制显隐；离开时清掉，绝不动宿主的 .panel-view 状态。
 */
(function () {
  'use strict';

  var CHANNELS = [
    { id: 'weixin', label: '微信', hint: 'iLink 个人微信 Bot · 扫码授权', docs: 'https://ilinkai.weixin.qq.com', qr: true },
    { id: 'feishu', label: '飞书', hint: '企业自建应用 · App ID + Secret', docs: 'https://open.feishu.cn/app' },
    { id: 'dingtalk', label: '钉钉', hint: '机器人 · Stream 模式', docs: 'https://open-dev.dingtalk.com' },
    { id: 'qqbot', label: 'QQ', hint: 'QQ 开放平台 · 官方 Bot', docs: 'https://q.qq.com' },
    { id: 'wecom', label: '企业微信', hint: '智能机器人 · Bot ID + Secret', docs: 'https://developer.work.weixin.qq.com' },
    { id: 'telegram', label: 'Telegram', hint: 'BotFather · Bot Token', docs: 'https://core.telegram.org/bots' },
    { id: 'slack', label: 'Slack', hint: 'Socket Mode · Bot + App Token', docs: 'https://api.slack.com/apps' },
    { id: 'discord', label: 'Discord', hint: 'Developer Portal · Bot Token', docs: 'https://discord.com/developers/applications' }
  ];

  /* 品牌 logo 与 dsh-im (plugin-src/client/channel-logos.js) 完全一致；
     外层 30×30 圆角方块、白/品牌底色也照抄 dsh-im 的 .dim-logo* 规则。 */
  var LOGOS = {
    weixin: { vb: '0 0 24 24', size: 19, body:
      '<path fill="currentColor" d="M8.691 2.188C3.891 2.188 0 5.476 0 9.53c0 2.212 1.17 4.203 3.002 5.55a.59.59 0 0 1 .213.665l-.39 1.48c-.019.07-.048.141-.048.213 0 .163.13.295.29.295a.326.326 0 0 0 .167-.054l1.903-1.114a.864.864 0 0 1 .717-.098 10.16 10.16 0 0 0 2.837.403c.276 0 .543-.027.811-.05-.857-2.578.157-4.972 1.932-6.446 1.703-1.415 3.882-1.98 5.853-1.838-.576-3.583-4.196-6.348-8.596-6.348zM5.785 5.991c.642 0 1.162.529 1.162 1.18a1.17 1.17 0 0 1-1.162 1.178A1.17 1.17 0 0 1 4.623 7.17c0-.651.52-1.18 1.162-1.18zm5.813 0c.642 0 1.162.529 1.162 1.18a1.17 1.17 0 0 1-1.162 1.178 1.17 1.17 0 0 1-1.162-1.178c0-.651.52-1.18 1.162-1.18zm5.34 2.867c-1.797-.052-3.746.512-5.28 1.786-1.72 1.428-2.687 3.72-1.78 6.22.942 2.453 3.666 4.229 6.884 4.229.826 0 1.622-.12 2.361-.336a.722.722 0 0 1 .598.082l1.584.926a.272.272 0 0 0 .14.047c.134 0 .24-.111.24-.247 0-.06-.023-.12-.038-.177l-.327-1.233a.582.582 0 0 1-.023-.156.49.49 0 0 1 .201-.398C23.024 18.48 24 16.82 24 14.98c0-3.21-2.931-5.837-6.656-6.088V8.89c-.135-.01-.27-.027-.407-.03zm-2.53 3.274c.535 0 .969.44.969.982a.976.976 0 0 1-.969.983.976.976 0 0 1-.969-.983c0-.542.434-.982.97-.982zm4.844 0c.535 0 .969.44.969.982a.976.976 0 0 1-.969.983.976.976 0 0 1-.969-.983c0-.542.434-.982.969-.982z"/>' },
    feishu: { vb: '0 0 24 24', size: 28, body:
      '<path fill="#00D6B9" d="M7.2 4.5h7.6c1.2 0 2.1.55 2.7 1.58 1.05 1.8 1.55 3.45 1.58 4.95-2.04-.62-4.2-.15-6.22 1.45C11.3 9.7 9.42 7.04 7.2 4.5Z"/>' +
      '<path fill="#1456B8" d="M10.8 13.55c3.3-2.93 5.72-4.24 9.47-2.52-1.2 1.45-2.27 4.18-3.86 5.43-1.67 1.31-3.9.5-5.61-.64v-2.27Z"/>' +
      '<path fill="#3370FF" d="M4.4 8.35c3.47 3.61 7.25 6.1 10.33 5.7 1.06-.14 2.2-.72 3.4-1.72-1.04 2.65-2.6 4.8-5.06 6-2.46 1.2-5.56.52-7.42-.72A2.76 2.76 0 0 1 4.4 15.3V8.35Z"/>' },
    dingtalk: { vb: '0 0 48 48', size: 24, body:
      '<path fill="currentColor" d="M37.05 22.783c-6.758-5.216-14.378-12.128-22.73-19.538-.655-.585-1.242-.354-1.536.42-1.88 4.973-.058 9.386 2.889 11.932s7.368 4.912 10.058 6.155c.105.049.013.203-.093.163-4.953-2.182-8.397-3.765-13.07-7.368-.497-.388-1.01-.242-1.07.521-.384 4.748 2.657 8.483 6.058 9.745 2.1.781 4.398 1.212 6.53 1.474.109.015.084.178-.027.178-2.747.01-6.058-.654-8.935-1.751-.606-.233-.818.25-.722.633.491 2.008 2.974 5.076 6.926 5.73a12 12 0 0 0 2.228.115c.164 0 .208.089.154.217q-2.685 4.6-2.803 4.797c-.091.152-.036.275.156.275h3.543c.164 0 .264.106.18.246l-4.958 8.196c-.191.328.035.565.395.301s15.212-11.133 15.636-11.448c.195-.142.148-.327-.124-.327h-3.18c-.206 0-.252-.14-.111-.28.14-.141 3.602-3.594 4.837-4.888 1.283-1.35 1.938-3.825-.231-5.498"/>' },
    qqbot: { vb: '0 0 24 24', size: 21, body:
      '<path fill="currentColor" d="M21.395 15.035a40 40 0 0 0-.803-2.264l-1.079-2.695c.001-.032.014-.562.014-.836C19.526 4.632 17.351 0 12 0S4.474 4.632 4.474 9.241c0 .274.013.804.014.836l-1.08 2.695a39 39 0 0 0-.802 2.264c-1.021 3.283-.69 4.643-.438 4.673.54.065 2.103-2.472 2.103-2.472 0 1.469.756 3.387 2.394 4.771-.612.188-1.363.479-1.845.835-.434.32-.379.646-.301.778.343.578 5.883.369 7.482.189 1.6.18 7.14.389 7.483-.189.078-.132.132-.458-.301-.778-.483-.356-1.233-.646-1.846-.836 1.637-1.384 2.393-3.302 2.393-4.771 0 0 1.563 2.537 2.103 2.472.251-.03.581-1.39-.438-4.673"/>' },
    wecom: { vb: '0 0 24 24', size: 22, body:
      '<path fill="none" stroke="#3370FF" stroke-width="2.35" stroke-linecap="round" stroke-linejoin="round" d="M17.7 14.5c1.05-1.12 1.65-2.52 1.65-4.03 0-3.82-3.58-6.92-8-6.92s-8 3.1-8 6.92 3.58 6.92 8 6.92c1.17 0 2.28-.22 3.28-.62"/>' +
      '<path fill="#07C160" d="M16.1 15.15c.7-.7 1.83-.7 2.53 0s.7 1.83 0 2.53-1.83.7-2.53 0-.7-1.83 0-2.53Z"/>' +
      '<path fill="#FFB800" d="M19.25 13.45a1.36 1.36 0 1 1 1.92 1.92 1.36 1.36 0 0 1-1.92-1.92Z"/>' +
      '<path fill="#FF7A00" d="M19.55 18.05a1.16 1.16 0 1 1 1.64 1.64 1.16 1.16 0 0 1-1.64-1.64Z"/>' +
      '<path fill="#3370FF" d="M15.25 18.75a.92.92 0 1 1 1.3 1.3.92.92 0 0 1-1.3-1.3Z"/>' },
    telegram: { vb: '0 0 24 24', size: 21, body:
      '<path fill="currentColor" d="M23.95 4.57c-.36-1.45-1.43-1.76-2.82-1.24L1.5 10.9c-1.34.52-1.32 1.27-.24 1.6l5.03 1.57 11.66-7.36c.55-.34 1.05-.16.64.21l-9.44 8.52-.37 5.12c.54 0 .78-.24 1.08-.53l2.59-2.51 5.38 3.97c.99.55 1.7.27 1.95-.92L23.95 4.57Z"/>' },
    slack: { vb: '0 0 100 100', size: 21, body:
      '<path fill="#36C5F0" d="M36.5 0A10.5 10.5 0 0 0 36.5 21H47V10.5A10.5 10.5 0 0 0 36.5 0ZM10.5 26a10.5 10.5 0 0 0 0 21h26a10.5 10.5 0 0 0 0-21Z"/>' +
      '<path fill="#2EB67D" d="M100 36.5A10.5 10.5 0 0 0 79 36.5V47h10.5A10.5 10.5 0 0 0 100 36.5ZM74 10.5a10.5 10.5 0 0 0-21 0v26a10.5 10.5 0 0 0 21 0Z"/>' +
      '<path fill="#ECB22E" d="M63.5 100a10.5 10.5 0 0 0 0-21H53v10.5A10.5 10.5 0 0 0 63.5 100ZM89.5 74a10.5 10.5 0 0 0 0-21h-26a10.5 10.5 0 0 0 0 21Z"/>' +
      '<path fill="#E01E5A" d="M0 63.5a10.5 10.5 0 0 0 21 0V53H10.5A10.5 10.5 0 0 0 0 63.5ZM26 89.5a10.5 10.5 0 0 0 21 0v-26a10.5 10.5 0 0 0-21 0Z"/>' },
    discord: { vb: '0 0 24 24', size: 21, body:
      '<path fill="currentColor" d="M20.32 4.37a19.8 19.8 0 0 0-4.89-1.51c-.21.38-.46.89-.63 1.29a18.4 18.4 0 0 0-5.59 0 13 13 0 0 0-.64-1.29c-1.71.29-3.36.8-4.89 1.52C.59 9.09-.25 13.68.17 18.2a19.9 19.9 0 0 0 6 3.04c.48-.66.91-1.36 1.28-2.1-.7-.26-1.37-.58-2-.96.17-.12.33-.25.49-.38 3.86 1.79 8.04 1.79 11.86 0 .16.13.32.26.49.38-.64.38-1.31.7-2.01.97.37.73.8 1.44 1.28 2.09a19.8 19.8 0 0 0 6-3.04c.49-5.24-.84-9.79-3.24-13.83ZM8.02 15.42c-1.16 0-2.11-1.07-2.11-2.38s.93-2.38 2.11-2.38c1.18 0 2.13 1.08 2.11 2.38 0 1.31-.93 2.38-2.11 2.38Zm7.95 0c-1.16 0-2.11-1.07-2.11-2.38s.93-2.38 2.11-2.38c1.18 0 2.13 1.08 2.11 2.38 0 1.31-.93 2.38-2.11 2.38Z"/>' }
  };

  var CH_ICON = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"/></svg>';
  var KB_ICON = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/><path d="M8 7h8"/><path d="M8 11h6"/></svg>';

  var _sel = (function () {
    try { return localStorage.getItem('hermes-ch-selected') || 'weixin'; } catch (e) { return 'weixin'; }
  })();
  var _data = null;
  var _statusTimer = null;
  var _kbQuery = '';
  var _kbSort = (function () {
    try { return localStorage.getItem('hermes-kb-sort') || 'name'; } catch (e) { return 'name'; }
  })();
  var _kbCollapsed = (function () {
    try {
      return new Set(JSON.parse(localStorage.getItem('hermes-kb-collapsed') || '[]'));
    } catch (e) { return new Set(); }
  })();

  function saveKbCollapsed() {
    try {
      localStorage.setItem('hermes-kb-collapsed', JSON.stringify(Array.from(_kbCollapsed)));
    } catch (e) {}
  }

  function q(id) { return document.getElementById(id); }
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function highlight(text) {
    var safe = esc(text);
    if (!_kbQuery) return safe;
    var needle = esc(_kbQuery).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    try {
      return safe.replace(new RegExp('(' + needle + ')', 'gi'), '<mark class="kb-mark">$1</mark>');
    } catch (e) { return safe; }
  }
  function channel(id) {
    for (var i = 0; i < CHANNELS.length; i++) if (CHANNELS[i].id === id) return CHANNELS[i];
    return CHANNELS[0];
  }

  /* ---------- 图标（dsh-im 同款） ---------- */
  function appIcon(id) {
    var logo = LOGOS[id];
    var tile = el('span', 'ch-app-icon ch-app-icon-' + id);
    if (!logo) { tile.textContent = (channel(id).label || '?').slice(0, 1); return tile; }
    tile.innerHTML = '<svg width="' + logo.size + '" height="' + logo.size + '" viewBox="' + logo.vb +
      '" aria-hidden="true" focusable="false">' + logo.body + '</svg>';
    return tile;
  }

  /* ---------- API ---------- */
  function api(path, opts) {
    return fetch(path, Object.assign({ credentials: 'same-origin' }, opts || {}))
      .then(function (r) {
        return r.json().catch(function () { return {}; }).then(function (body) {
          if (!r.ok) throw new Error(body && body.error ? body.error : 'HTTP ' + r.status);
          return body;
        });
      });
  }

  function gatewayState(gw) {
    var g = (_data && _data.gateway) || {};
    if (!g.reachable) return { level: 'off', label: '网关未连接', detail: g.error || '' };
    if (gw && gw.state === 'connected') return { level: 'ok', label: '已连接', detail: '' };
    if (gw && (gw.error_message || gw.needs_attention)) {
      return { level: 'err', label: '连接异常', detail: gw.error_message || gw.error_code || '' };
    }
    if (gw && gw.state && gw.state !== 'disconnected' && gw.state !== 'stopped') {
      return { level: 'wait', label: '连接中', detail: '' };
    }
    return { level: 'wait', label: '等待连接', detail: '' };
  }

  function channelState(info) {
    if (!info) return { level: 'off', label: '未配置', detail: '' };
    if (!info.configured) return { level: 'off', label: '待填写', detail: '缺少：' + (info.missing || []).join('、') };
    if (!info.enabled) return { level: 'off', label: '未启用', detail: '' };
    return gatewayState(info.gateway);
  }

  function dotClass(state) { return 'ch-dot ch-dot-' + state.level; }

  /* ---------- 消息渠道 ---------- */
  function stopStatusTimer() {
    if (_statusTimer) { clearInterval(_statusTimer); _statusTimer = null; }
  }

  function startStatusTimer() {
    stopStatusTimer();
    _statusTimer = setInterval(function () {
      var panel = document.getElementById('mainChannels');
      if (!panel || !panel.classList.contains('hermes-ext-visible')) {
        stopStatusTimer();
        return;
      }
      refreshStatus();
    }, 8000);
  }

  function refreshStatus() {
    return api('/api/channels/status').then(function (d) {
      if (!_data) return;
      _data.gateway = d.gateway || _data.gateway;
      var plats = d.platforms || {};
      Object.keys(_data.channels || {}).forEach(function (id) {
        _data.channels[id].gateway = plats[id] || null;
      });
      renderChannels(_data);
    }).catch(function () {});
  }

  function loadChannels() {
    var body = q('mainChannelsBody');
    if (!body) return Promise.resolve();
    body.textContent = '加载中…';
    return api('/api/channels').then(function (data) {
      _data = data;
      renderChannels(data);
      startStatusTimer();
    }).catch(function (e) {
      body.textContent = '读取失败：' + e.message;
    });
  }

  function renderChannels(data) {
    var body = q('mainChannelsBody');
    if (!body) return;
    var gw = data.gateway || {};
    body.innerHTML = '';

    var head = el('div', 'ch-head');
    var titleWrap = el('div', 'ch-head-title');
    titleWrap.appendChild(el('h2', '', '消息渠道'));
    var counts = { enabled: 0, connected: 0 };
    CHANNELS.forEach(function (c) {
      var info = (data.channels || {})[c.id] || {};
      if (info.enabled) counts.enabled += 1;
      if (info.gateway && info.gateway.state === 'connected') counts.connected += 1;
    });
    titleWrap.appendChild(el('span', 'ch-summary',
      '已启用 ' + counts.enabled + '/' + CHANNELS.length + ' · 已连接 ' + counts.connected));
    var gpill = el('span', 'ch-gw' + (gw.reachable ? (gw.running ? ' ok' : ' wait') : ' err'));
    gpill.appendChild(el('span', 'ch-gw-dot'));
    gpill.appendChild(el('span', '', gw.reachable
      ? ('Gateway ' + (gw.version || '') + (gw.running ? ' 运行中' : ' 已停止'))
      : 'Gateway 未连接'));
    titleWrap.appendChild(gpill);
    head.appendChild(titleWrap);

    var actions = el('div', 'ch-head-actions');
    var refresh = el('button', 'ch-ghost', '刷新');
    refresh.type = 'button';
    refresh.onclick = function () { loadChannels(); };
    var enableCfg = el('button', 'ch-ghost', '启用已配置');
    enableCfg.type = 'button';
    enableCfg.onclick = function () {
      if (!confirm('启用所有已填写凭据的渠道？')) return;
      bulkAction('enable-configured', enableCfg);
    };
    var disableAll = el('button', 'ch-ghost', '全部停用');
    disableAll.type = 'button';
    disableAll.onclick = function () {
      if (!confirm('停用全部渠道？（凭据保留）')) return;
      bulkAction('disable-all', disableAll);
    };
    var exportBtn = el('button', 'ch-ghost', '导出配置');
    exportBtn.type = 'button';
    exportBtn.onclick = function () {
      window.open('/api/channels/export', '_blank', 'noopener');
    };
    var restart = el('button', 'ch-ghost', '重启网关');
    restart.type = 'button';
    restart.onclick = function () { restartGateway(restart); };
    actions.appendChild(refresh);
    actions.appendChild(enableCfg);
    actions.appendChild(disableAll);
    actions.appendChild(exportBtn);
    actions.appendChild(restart);
    head.appendChild(actions);
    body.appendChild(head);

    var split = el('div', 'ch-split');
    var rail = el('div', 'ch-rail');
    CHANNELS.forEach(function (ch) {
      var info = (data.channels || {})[ch.id] || {};
      var st = channelState(info);
      var item = el('button', 'ch-rail-item' + (ch.id === _sel ? ' selected' : ''));
      item.type = 'button';
      item.appendChild(appIcon(ch.id));
      var copy = el('span', 'ch-rail-copy');
      copy.appendChild(el('span', 'ch-rail-name', ch.label));
      var line = el('span', 'ch-rail-status');
      line.appendChild(el('span', dotClass(st)));
      line.appendChild(el('span', '', st.label));
      copy.appendChild(line);
      item.appendChild(copy);
      item.onclick = function () {
        _sel = ch.id;
        try { localStorage.setItem('hermes-ch-selected', ch.id); } catch (e) {}
        renderChannels(data);
      };
      rail.appendChild(item);
    });
    split.appendChild(rail);
    split.appendChild(renderDetail(data));
    body.appendChild(split);

    body.appendChild(el('p', 'ch-note',
      '修改凭据或启用状态后需重启 Gateway 才会生效；应用中心「停用 → 启用」会重启全部进程。'));
  }

  var _detailTab = {};

  function fieldBucket(key) {
    if (/_ALLOWED_USERS$/.test(key) || /_ALLOW_ALL_USERS$/.test(key)) return 'access';
    if (/(BASE_URL|WEBHOOK|PORTAL_HOST|SANDBOX|MARKDOWN_SUPPORT|STT_|HOME_CHANNEL_NAME|THREAD_ID)/.test(key)) return 'advanced';
    return 'setup';
  }

  function tabLabel(t) {
    return t === 'access' ? '访问控制' : (t === 'advanced' ? '高级' : '接入');
  }

  /* Allowlist editor modelled on dsh-im: chips + Enter to add + × to remove. */
  function allowlistEditor(ch, f) {
    var values = String(f.value || '').split(',').map(function (s) { return s.trim(); }).filter(Boolean);
    var wrap = el('div', 'ch-allow');
    wrap.setAttribute('data-env', f.key);
    wrap.setAttribute('data-ch', ch.id);
    var chips = el('div', 'ch-chips');
    var input = document.createElement('input');
    input.className = 'ch-allow-input';
    input.placeholder = '输入后回车添加';
    input.autocomplete = 'off';
    input.spellcheck = false;

    function sync() { wrap.setAttribute('data-value', values.join(',')); }
    function paint() {
      chips.innerHTML = '';
      values.forEach(function (v, i) {
        var chip = el('span', 'ch-chip' + (v === '*' ? ' ch-chip-all' : ''));
        chip.appendChild(el('span', 'ch-chip-text', v));
        var x = el('button', 'ch-chip-x', '×');
        x.type = 'button';
        x.setAttribute('aria-label', '移除 ' + v);
        x.onclick = function () { values.splice(i, 1); paint(); };
        chip.appendChild(x);
        chips.appendChild(chip);
      });
      chips.appendChild(input);
      sync();
    }
    function add() {
      var raw = input.value.trim();
      if (!raw) return;
      raw.split(',').forEach(function (part) {
        part = part.trim();
        if (part && values.indexOf(part) === -1) values.push(part);
      });
      input.value = '';
      paint();
      input.focus();
    }
    input.onkeydown = function (ev) {
      if (ev.key === 'Enter' || ev.key === ',') { ev.preventDefault(); add(); }
      else if (ev.key === 'Backspace' && !input.value && values.length) {
        values.pop(); paint(); input.focus();
      }
    };
    input.onblur = add;

    paint();
    wrap.appendChild(el('label', 'ch-key', f.label || f.key));
    wrap.appendChild(chips);
    return wrap;
  }

  /* Hermes spells "everyone" as a separate *_ALLOW_ALL_USERS switch, not a
     `*` entry in the allowlist — render that field as a switch. */
  function allowAllRow(ch, f) {
    var row = el('div', 'ch-toggle-row ch-allow-all');
    row.setAttribute('data-env', f.key);
    row.setAttribute('data-ch', ch.id);
    var on = /^(true|1|yes)$/i.test(String(f.value || ''));
    row.setAttribute('data-value', on ? 'true' : 'false');
    var text = el('div', 'ch-toggle-text');
    text.appendChild(el('span', 'ch-toggle-label', f.label || f.key));
    text.appendChild(el('span', 'ch-toggle-hint', '开启后忽略白名单，任何用户都能触发'));
    var lab = el('label', 'ch-switch');
    var cb = document.createElement('input');
    cb.type = 'checkbox';
    cb.checked = on;
    cb.onchange = function () { row.setAttribute('data-value', cb.checked ? 'true' : 'false'); };
    lab.appendChild(cb);
    lab.appendChild(el('span', 'ch-switch-track'));
    row.appendChild(text);
    row.appendChild(lab);
    return row;
  }

  function renderFields(ch, items, bucket) {
    var pane = el('div', 'ch-tabpane');
    pane.setAttribute('role', 'tabpanel');
    var grid = el('div', 'ch-fields');
    items.filter(function (f) { return fieldBucket(f.key) === bucket; }).forEach(function (f) {
      if (bucket === 'access') {
        grid.appendChild(/_ALLOW_ALL_USERS$/.test(f.key) ? allowAllRow(ch, f) : allowlistEditor(ch, f));
        return;
      }
      var row = el('div', 'ch-row');
      var key = el('label', 'ch-key', f.label || f.key);
      key.title = f.key;
      row.appendChild(key);
      var input = document.createElement('input');
      input.type = f.secret ? 'password' : 'text';
      input.setAttribute('data-env', f.key);
      input.setAttribute('data-ch', ch.id);
      input.autocomplete = 'off';
      input.spellcheck = false;
      input.placeholder = f.present ? '已配置（留空保持不变）' : '未配置';
      if (!f.secret) input.value = f.value || '';
      row.appendChild(input);
      if (f.secret && f.present) row.appendChild(el('span', 'ch-set', '已设置'));
      grid.appendChild(row);
    });
    if (!grid.children.length) {
      pane.appendChild(el('p', 'ch-empty', '这一页没有需要配置的项。'));
    } else {
      pane.appendChild(grid);
    }
    return pane;
  }

  function savePane(ch, pane, btn) {
    var msg = pane.querySelector('.ch-msg');
    var payload = { name: ch.id, env: {} };
    pane.querySelectorAll('input[data-env][data-ch]').forEach(function (i) {
      if (i.value.trim()) payload.env[i.getAttribute('data-env')] = i.value.trim();
    });
    pane.querySelectorAll('.ch-allow[data-env]').forEach(function (w) {
      var v = w.getAttribute('data-value') || '';
      /* empty list = explicit clear (backend removes the env key) */
      payload.env[w.getAttribute('data-env')] = v ? v : null;
    });
    pane.querySelectorAll('.ch-allow-all[data-env]').forEach(function (w) {
      payload.env[w.getAttribute('data-env')] = w.getAttribute('data-value') || 'false';
    });
    btn.disabled = true;
    if (msg) msg.textContent = '保存中…';
    api('/api/channels', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    }).then(function (res) {
      if (!res.ok) throw new Error(res.error || '保存失败');
      if (msg) msg.textContent = '已保存 · 重启 Gateway 生效';
      setTimeout(loadChannels, 500);
    }).catch(function (e) {
      if (msg) msg.textContent = '失败：' + e.message;
      btn.disabled = false;
    });
  }

  function paneFooter(ch, pane) {
    var foot = el('div', 'ch-detail-foot');
    foot.appendChild(el('span', 'ch-msg'));
    var save = el('button', 'ch-save', '保存');
    save.type = 'button';
    save.onclick = function () { savePane(ch, pane, save); };
    foot.appendChild(save);
    return foot;
  }

  function renderDetail(data) {
    var ch = channel(_sel);
    var info = (data.channels || {})[ch.id] || { items: [], enabled: false };
    var st = channelState(info);
    var detail = el('div', 'ch-detail');
    var card = el('div', 'ch-detail-card');

    var top = el('div', 'ch-detail-head');
    top.appendChild(appIcon(ch.id));
    var titleBox = el('div', 'ch-detail-titlebox');
    titleBox.appendChild(el('h3', 'ch-detail-title', ch.label));
    titleBox.appendChild(el('p', 'ch-detail-sub', ch.hint || ''));
    top.appendChild(titleBox);
    var pill = el('span', 'ch-pill ch-pill-' + st.level);
    pill.appendChild(el('span', dotClass(st)));
    pill.appendChild(el('span', '', st.label));
    top.appendChild(pill);
    card.appendChild(top);

    if (st.detail) card.appendChild(el('p', 'ch-alert', st.detail));
    if (info.available === false) {
      card.appendChild(el('p', 'ch-alert',
        '本包未内置该渠道插件（Hermes 1.0 起，飞书/微信之外需单独安装），开关会失败。'));
    }

    var recent = info.recent || {};
    if (recent.sessions) {
      var when = '';
      if (recent.last_active) {
        var d = new Date(recent.last_active);
        when = isNaN(d.getTime()) ? recent.last_active : d.toLocaleString('zh-CN');
      }
      card.appendChild(el('p', 'ch-recent',
        '最近会话 ' + recent.sessions + ' 个' + (when ? ' · 最后活跃 ' + when : '')));
    }

    var items = info.items || [];
    var current = _detailTab[ch.id] || 'setup';
    var tabs = el('div', 'ch-tabs');
    tabs.setAttribute('role', 'tablist');
    ['setup', 'access', 'advanced'].forEach(function (t) {
      var count = items.filter(function (f) { return fieldBucket(f.key) === t; }).length;
      var b = el('button', 'ch-tab' + (t === current ? ' active' : ''));
      b.type = 'button';
      b.setAttribute('role', 'tab');
      b.setAttribute('aria-selected', t === current ? 'true' : 'false');
      b.appendChild(el('span', '', tabLabel(t)));
      if (count) b.appendChild(el('span', 'ch-tab-count', String(count)));
      b.onclick = function () { _detailTab[ch.id] = t; renderChannels(_data || data); };
      tabs.appendChild(b);
    });
    card.appendChild(tabs);

    var pane = renderFields(ch, items, current);

    if (current === 'setup') {
      if (ch.qr) {
        var qrBox = el('div', 'ch-qr-box');
        qrBox.style.display = 'none';
        var qrBtn = el('button', 'ch-primary', '扫码接入微信机器人');
        qrBtn.type = 'button';
        qrBtn.onclick = function () { startWeixinQr(qrBox, qrBtn); };
        var qrRow = el('div', 'ch-qr-row');
        qrRow.appendChild(qrBtn);
        pane.insertBefore(qrRow, pane.firstChild);
        pane.insertBefore(qrBox, qrRow.nextSibling);
      }

      var toggleRow = el('div', 'ch-toggle-row');
      var toggleText = el('div', 'ch-toggle-text');
      toggleText.appendChild(el('span', 'ch-toggle-label', '启用此渠道'));
      toggleText.appendChild(el('span', 'ch-toggle-hint',
        info.enabled ? 'Gateway 会加载该平台适配器' : '关闭时保留凭据，但不连接'));
      toggleRow.appendChild(toggleText);
      var label = el('label', 'ch-switch');
      var cb = document.createElement('input');
      cb.type = 'checkbox';
      cb.checked = !!info.enabled;
      cb.setAttribute('data-toggle', ch.id);
      cb.onchange = function () {
        var enabled = cb.checked;
        cb.disabled = true;
        api('/api/channels', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name: ch.id, enabled: enabled })
        }).then(function () {
          loadChannels();
        }).catch(function (e) {
          cb.checked = !enabled;
          alert('切换失败：' + e.message);
        }).finally(function () { cb.disabled = false; });
      };
      label.appendChild(cb);
      label.appendChild(el('span', 'ch-switch-track'));
      toggleRow.appendChild(label);
      pane.insertBefore(toggleRow, pane.firstChild);
    }

    if (current === 'advanced' && ch.docs) {
      var docs = el('a', 'ch-docs', '配置文档 ↗');
      docs.href = ch.docs; docs.target = '_blank'; docs.rel = 'noreferrer noopener';
      pane.appendChild(docs);
    }

    pane.appendChild(paneFooter(ch, pane));
    card.appendChild(pane);
    detail.appendChild(card);
    return detail;
  }

  function bulkAction(action, btn) {
    if (btn) btn.disabled = true;
    api('/api/channels/bulk', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action: action })
    }).then(function (res) {
      if (!res.ok) throw new Error(res.error || '失败');
      return loadChannels();
    }).catch(function (e) {
      alert('批量操作失败：' + e.message);
    }).finally(function () { if (btn) btn.disabled = false; });
  }

  function restartGateway(btn) {
    var beforeId = null;
    var label = btn ? btn.textContent : '';
    if (btn) { btn.disabled = true; btn.textContent = '重启中…'; }
    api('/api/channels/status').then(function (d) {
      var g = d.gateway || {};
      beforeId = (g.pid != null) ? g.pid : g.started_at;
      return api('/api/channels/restart', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ target: 'gateway' })
      });
    }).then(function () {
      var started = Date.now();
      var timer = setInterval(function () {
        api('/api/channels/status').then(function (d) {
          var g = d.gateway || {};
          var currentId = (g.pid != null) ? g.pid : g.started_at;
          /* Old process stays "running" for ~2s after the POST, so compare the
             gateway pid (server_started_at is not in /health/detailed). */
          var changed = (beforeId == null || currentId == null)
            ? (Date.now() - started > 3000)
            : currentId !== beforeId;
          if (g.reachable && changed) {
            clearInterval(timer);
            if (btn) {
              btn.disabled = false;
              btn.textContent = '已重启';
              setTimeout(function () { btn.textContent = label || '重启网关'; }, 1600);
            }
            refreshStatus();
          } else if (Date.now() - started > 30000) {
            clearInterval(timer);
            if (btn) { btn.disabled = false; btn.textContent = label || '重启网关'; }
            alert('重启超时：请到应用中心「停用 → 启用」');
          }
        }).catch(function () {});
      }, 1000);
    }).catch(function (e) {
      if (btn) { btn.disabled = false; btn.textContent = label || '重启网关'; }
      alert('重启失败：' + e.message);
    });
  }

  function startWeixinQr(box, btn) {
    box.style.display = '';
    box.innerHTML = '<div class="ch-qr-tip">正在获取二维码…</div>';
    if (btn) btn.disabled = true;
    api('/api/channels/weixin/qr').then(function (data) {
      if (!data.ok) {
        box.innerHTML = '<div class="ch-qr-tip">获取失败：' + esc(data.error || '') + '</div>';
        if (btn) btn.disabled = false;
        return;
      }
      box.innerHTML = '';
      box.appendChild(el('div', 'ch-qr-tip', '请用微信扫描（约 8 分钟内有效）'));
      var wrap = el('div', 'ch-qr-img');
      if (data.image) {
        var img = document.createElement('img');
        img.alt = '微信二维码';
        img.src = 'data:image/png;base64,' + data.image;
        wrap.appendChild(img);
      } else if (data.url) {
        var a = document.createElement('a');
        a.className = 'ch-qr-link'; a.href = data.url; a.target = '_blank';
        a.textContent = '打开二维码链接';
        wrap.appendChild(a);
      }
      var status = el('div', 'ch-qr-status', '等待扫码…');
      box.appendChild(wrap);
      box.appendChild(status);
      pollWeixinQr(data.qrcode, status, btn);
    }).catch(function (e) {
      box.innerHTML = '<div class="ch-qr-tip">获取失败：' + esc(e.message) + '</div>';
      if (btn) btn.disabled = false;
    });
  }

  function pollWeixinQr(qrcode, status, btn) {
    var tries = 0;
    var timer = setInterval(function () {
      if (++tries > 240) {
        clearInterval(timer);
        status.textContent = '二维码已超时，请重新获取';
        if (btn) btn.disabled = false;
        return;
      }
      api('/api/channels/weixin/qr/status?qrcode=' + encodeURIComponent(qrcode)).then(function (d) {
        if (!d.ok) return;
        if (d.status === 'scaned' || d.status === 'scaned_but_redirect') status.textContent = '已扫码，请在微信里确认…';
        if (d.status === 'expired') {
          status.textContent = '二维码已过期，请重新获取';
          clearInterval(timer);
          if (btn) btn.disabled = false;
        }
        if (d.status === 'confirmed') {
          clearInterval(timer);
          status.textContent = '绑定成功：' + (d.account_id || '');
          if (btn) btn.disabled = false;
          loadChannels();
        }
      }).catch(function () {});
    }, 2000);
  }

  /* ---------- 知识库 ---------- */
  function loadKnowledge() {
    var body = q('mainKnowledgeBody');
    if (!body) return;
    body.textContent = '加载中…';
    var url = '/api/knowledge' + (_kbQuery ? '?q=' + encodeURIComponent(_kbQuery) : '');
    api(url).then(function (data) {
      if (!data.ok) { body.textContent = '读取失败：' + (data.error || 'unknown'); return; }
      renderKnowledge(data);
    }).catch(function (e) { body.textContent = '读取失败：' + e.message; });
  }

  function renderKnowledge(data) {
    var body = q('mainKnowledgeBody');
    if (!body) return;
    // Re-read on every render: the shell may inject this script before the
    // page-level localStorage writes settle (deep-link screenshots, reload).
    try {
      _kbCollapsed = new Set(JSON.parse(localStorage.getItem('hermes-kb-collapsed') || '[]'));
    } catch (e) {}
    body.innerHTML = '';

    var head = el('div', 'kb-head');
    var search = document.createElement('input');
    search.type = 'search';
    search.className = 'kb-search';
    search.placeholder = '搜索标题或正文…';
    search.value = _kbQuery;
    var timer = null;
    search.oninput = function () {
      clearTimeout(timer);
      timer = setTimeout(function () {
        _kbQuery = search.value.trim();
        loadKnowledge();
      }, 320);
    };
    head.appendChild(search);
    head.appendChild(el('span', 'kb-count',
      (_kbQuery ? '匹配 ' : '共 ') + data.files.length + ' 篇'));
    var foldAll = el('button', 'kb-tool', '全部折叠');
    foldAll.type = 'button';
    foldAll.onclick = function () {
      Object.keys(groupDirs(data.files)).forEach(function (d) { _kbCollapsed.add(d); });
      saveKbCollapsed();
      renderKnowledge(data);
    };
    var unfoldAll = el('button', 'kb-tool', '全部展开');
    unfoldAll.type = 'button';
    unfoldAll.onclick = function () {
      _kbCollapsed.clear();
      saveKbCollapsed();
      renderKnowledge(data);
    };
    var tools = el('span', 'kb-tools');
    var newBtn = el('button', 'kb-tool kb-new', '+ 新建');
    newBtn.type = 'button';
    newBtn.onclick = function () {
      var today = new Date();
      var stamp = today.getFullYear() + '-' + String(today.getMonth() + 1).padStart(2, '0')
        + '-' + String(today.getDate()).padStart(2, '0');
      renderEditor(stamp + '.md', '', null, true);
    };
    var sortBtn = el('button', 'kb-tool', _kbSort === 'time' ? '按时间' : '按名称');
    sortBtn.type = 'button';
    sortBtn.title = '切换排序';
    sortBtn.onclick = function () {
      _kbSort = _kbSort === 'time' ? 'name' : 'time';
      try { localStorage.setItem('hermes-kb-sort', _kbSort); } catch (e) {}
      renderKnowledge(data);
    };
    tools.appendChild(newBtn);
    tools.appendChild(sortBtn);
    tools.appendChild(foldAll);
    tools.appendChild(unfoldAll);
    head.appendChild(tools);
    body.appendChild(head);

    if (!data.files.length) {
      body.appendChild(el('div', 'kb-empty', _kbQuery ? '没有匹配的笔记' : '（知识库为空）'));
      return;
    }

    var byDir = groupDirs(data.files);
    var wrap = el('div', 'kb-list');
    Object.keys(byDir).sort().forEach(function (d) {
      var group = el('div', 'kb-group');
      var collapsed = !_kbQuery && _kbCollapsed.has(d);
      if (collapsed) group.classList.add('collapsed');
      var header = el('button', 'kb-dir');
      header.type = 'button';
      header.appendChild(el('span', 'kb-chevron', collapsed ? '▸' : '▾'));
      header.appendChild(el('span', 'kb-dir-name', d || '根目录'));
      header.appendChild(el('span', 'kb-dir-count', String(byDir[d].length)));
      header.onclick = function () {
        if (_kbCollapsed.has(d)) _kbCollapsed.delete(d); else _kbCollapsed.add(d);
        saveKbCollapsed();
        var isCollapsed = _kbCollapsed.has(d);
        group.classList.toggle('collapsed', isCollapsed);
        header.querySelector('.kb-chevron').textContent = isCollapsed ? '▸' : '▾';
      };
      group.appendChild(header);
      byDir[d].forEach(function (f) {
        var b = el('button', 'kb-item');
        b.type = 'button';
        var row = el('span', 'kb-item-main');
        var nameEl = el('span', 'kb-item-name');
        nameEl.innerHTML = highlight(d ? f.path.slice(d.length + 1) : f.path);
        row.appendChild(nameEl);
        row.appendChild(el('span', 'kb-item-meta',
          new Date(f.mtime * 1000).toLocaleDateString('zh-CN') + ' · ' + fmtSize(f.size)));
        b.appendChild(row);
        if (f.snippet) {
          var snip = el('span', 'kb-item-snippet');
          snip.innerHTML = highlight(f.snippet);
          b.appendChild(snip);
        }
        b.onclick = function () { renderNote(f.path); };
        group.appendChild(b);
      });
      wrap.appendChild(group);
    });
    body.appendChild(wrap);
  }

  function groupDirs(files) {
    var byDir = {};
    files.forEach(function (f) {
      var i = f.path.lastIndexOf('/');
      var d = i < 0 ? '' : f.path.slice(0, i);
      (byDir[d] = byDir[d] || []).push(f);
    });
    Object.keys(byDir).forEach(function (d) {
      byDir[d].sort(function (a, b) {
        if (_kbSort === 'time') return b.mtime - a.mtime || a.path.localeCompare(b.path);
        return a.path.localeCompare(b.path, 'zh-CN');
      });
    });
    return byDir;
  }

  function fmtSize(n) {
    if (n < 1024) return n + ' B';
    if (n < 1024 * 1024) return (n / 1024).toFixed(1) + ' KB';
    return (n / 1024 / 1024).toFixed(1) + ' MB';
  }

  function renderNote(rel) {
    var body = q('mainKnowledgeBody');
    if (!body) return;
    body.textContent = '加载中…';
    api('/api/knowledge?file=' + encodeURIComponent(rel)).then(function (data) {
      body.innerHTML = '';
      var bar = el('div', 'kb-bar');
      var back = el('button', 'kb-back', '← 返回列表');
      back.type = 'button';
      back.onclick = function () { loadKnowledge(); };
      bar.appendChild(back);
      bar.appendChild(el('span', 'kb-title', rel));
      if (data.ok) {
        bar.appendChild(el('span', 'kb-meta',
          new Date(data.mtime * 1000).toLocaleDateString('zh-CN') + ' · ' + fmtSize(data.size)));
        var edit = el('button', 'kb-tool', '编辑');
        edit.type = 'button';
        edit.onclick = function () { renderEditor(rel, data.content || '', data.mtime, false); };
        bar.appendChild(edit);
        var copy = el('button', 'kb-tool', '复制路径');
        copy.type = 'button';
        copy.onclick = function () {
          var done = function () { copy.textContent = '已复制'; setTimeout(function () { copy.textContent = '复制路径'; }, 1500); };
          if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText('/vol1/@apphome/hermes-webui/data/knowledge/' + rel).then(done).catch(done);
          } else { done(); }
        };
        bar.appendChild(copy);
      }
      body.appendChild(bar);
      var wrap = el('div', 'kb-content');
      if (!data.ok) {
        wrap.textContent = '读取失败：' + (data.error || 'unknown');
      } else {
        wrap.innerHTML = renderMarkdown(data.content || '');
      }
      body.appendChild(wrap);
    }).catch(function (e) { body.textContent = '读取失败：' + e.message; });
  }

  function renderEditor(file, content, mtime, isNew) {
    var body = q('mainKnowledgeBody');
    if (!body) return;
    body.innerHTML = '';

    var bar = el('div', 'kb-bar');
    var cancel = el('button', 'kb-back', '← 取消');
    cancel.type = 'button';
    cancel.onclick = function () { if (isNew) loadKnowledge(); else renderNote(file); };
    bar.appendChild(cancel);
    var pathInput = null;
    if (isNew) {
      pathInput = document.createElement('input');
      pathInput.className = 'kb-path-input';
      pathInput.value = file;
      pathInput.placeholder = '相对路径，例如 技能使用/2026-10-29.md';
      pathInput.spellcheck = false;
      bar.appendChild(pathInput);
    } else {
      bar.appendChild(el('span', 'kb-title', file));
    }
    body.appendChild(bar);

    var area = document.createElement('textarea');
    area.className = 'kb-editor';
    area.value = content || '';
    area.spellcheck = false;
    area.placeholder = 'Markdown 正文…';
    body.appendChild(area);

    var foot = el('div', 'kb-editor-foot');
    var msg = el('span', 'kb-msg');
    foot.appendChild(msg);
    var save = el('button', 'ch-save', isNew ? '创建笔记' : '保存');
    save.type = 'button';
    foot.appendChild(save);
    body.appendChild(foot);

    function submit(force) {
      var target = isNew ? (pathInput.value || '').trim() : file;
      if (!target) { msg.textContent = '请填写文件名'; return; }
      var payload = { file: target, content: area.value };
      if (isNew) payload.create = true;
      else if (!force) payload.mtime = mtime;
      save.disabled = true;
      msg.textContent = '保存中…';
      fetch('/api/knowledge', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      }).then(function (r) {
        return r.json().catch(function () { return {}; }).then(function (j) { return { status: r.status, j: j }; });
      }).then(function (res) {
        if (res.j.ok) { renderNote(res.j.path || target); return; }
        if (res.status === 409 && res.j.conflict) {
          msg.textContent = '文件已被其他修改';
          var force = el('button', 'kb-tool', '覆盖保存');
          force.type = 'button';
          force.onclick = function () { force.remove(); submit(true); };
          foot.insertBefore(force, save);
          return;
        }
        msg.textContent = '失败：' + (res.j.error || ('HTTP ' + res.status));
      }).catch(function (e) {
        msg.textContent = '保存失败：' + e.message;
      }).finally(function () { save.disabled = false; });
    }
    save.onclick = function () { submit(false); };
    area.focus();
    if (!isNew) {
      area.setSelectionRange(area.value.length, area.value.length);
    }
  }
  function renderMarkdown(src) {
    var text = String(src).replace(/\r\n?/g, '\n');
    // strip YAML frontmatter (Obsidian notes start with --- ... ---)
    text = text.replace(/^---\n[\s\S]*?\n---\n/, '');
    var lines = text.split('\n');
    var out = [];
    var inCode = false;
    var inList = false;

    function inline(raw) {
      var s = esc(raw);
      s = s.replace(/`([^`]+)`/g, '<code>$1</code>');
      s = s.replace(/\[\[([^\]]+)\]\]/g, '<span class="kb-wikilink">$1</span>');
      s = s.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
      s = s.replace(/(^|[^*])\*([^*]+)\*/g, '$1<em>$2</em>');
      s = s.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,
        '<a href="$2" target="_blank" rel="noreferrer noopener">$1</a>');
      return s;
    }

    for (var i = 0; i < lines.length; i++) {
      var line = lines[i];
      if (/^\s*```/.test(line)) {
        if (inList) { out.push('</ul>'); inList = false; }
        out.push(inCode ? '</code></pre>' : '<pre><code>');
        inCode = !inCode;
        continue;
      }
      if (inCode) { out.push(esc(line)); continue; }

      // table: a | b | c  followed by |---|
      if (/^\s*\|.*\|\s*$/.test(line) && i + 1 < lines.length && /^\s*\|[\s:|-]+\|\s*$/.test(lines[i + 1])) {
        if (inList) { out.push('</ul>'); inList = false; }
        var cells = splitRow(line);
        var html = '<table><thead><tr>' + cells.map(function (c) {
          return '<th>' + inline(c) + '</th>';
        }).join('') + '</tr></thead><tbody>';
        i += 2;
        while (i < lines.length && /^\s*\|.*\|\s*$/.test(lines[i])) {
          html += '<tr>' + splitRow(lines[i]).map(function (c) {
            return '<td>' + inline(c) + '</td>';
          }).join('') + '</tr>';
          i++;
        }
        i--;
        out.push(html + '</tbody></table>');
        continue;
      }

      var m;
      if ((m = line.match(/^(#{1,6})\s+(.*)$/))) {
        if (inList) { out.push('</ul>'); inList = false; }
        var lv = m[1].length;
        out.push('<h' + lv + '>' + inline(m[2]) + '</h' + lv + '>');
        continue;
      }
      if (/^\s*([-*+])\s+/.test(line)) {
        if (!inList) { out.push('<ul>'); inList = true; }
        out.push('<li>' + inline(line.replace(/^\s*([-*+])\s+/, '')) + '</li>');
        continue;
      }
      if ((m = line.match(/^(\d+)\.\s+(.*)$/))) {
        if (inList) { out.push('</ul>'); inList = false; }
        out.push('<div class="kb-ol">' + m[1] + '. ' + inline(m[2]) + '</div>');
        continue;
      }
      if (inList) { out.push('</ul>'); inList = false; }
      if (/^\s*>\s?/.test(line)) { out.push('<blockquote>' + inline(line.replace(/^\s*>\s?/, '')) + '</blockquote>'); continue; }
      if (/^\s*(---+|\*\*\*+)\s*$/.test(line)) { out.push('<hr>'); continue; }
      if (!line.trim()) { out.push(''); continue; }
      out.push('<p>' + inline(line) + '</p>');
    }
    if (inList) out.push('</ul>');
    if (inCode) out.push('</code></pre>');
    return out.join('\n');
  }

  function splitRow(line) {
    var s = line.trim();
    if (s.charAt(0) === '|') s = s.slice(1);
    if (s.charAt(s.length - 1) === '|') s = s.slice(0, -1);
    return s.split('|').map(function (c) { return c.trim(); });
  }

  /* ---------- 原生面板集成 ---------- */
  function mainEl() {
    return document.querySelector('main.main') || document.querySelector('main');
  }

  function mainViews() {
    var main = mainEl();
    if (!main) return [];
    return Array.prototype.slice.call(main.children).filter(function (v) {
      return v.classList && v.classList.contains('main-view');
    });
  }

  function buildPanel(id) {
    var existing = document.getElementById(id);
    if (existing) return existing;
    var main = mainEl();
    if (!main) return null;
    var sec = document.createElement('section');
    sec.id = id;
    sec.className = 'main-view main-extension-panel';
    sec.hidden = true;
    sec.innerHTML = '<div class="ch-panel-body" id="' + id + 'Body"></div>';
    main.appendChild(sec);
    return sec;
  }

  function showPanel(id) {
    var target = document.getElementById(id);
    if (!target) return;
    var token = id === 'mainChannels' ? 'channels' : 'knowledge';
    var main = mainEl();
    if (main) {
      main.classList.add('hermes-ext-open');
      /* The host recognises extension main views as `showing-x-<token>` and
         uses it to keep the sidebar entry active when the phone drawer is
         reopened. This is the same contract native panels use. */
      Array.prototype.slice.call(main.classList)
        .filter(function (c) { return c.indexOf('showing-x-') === 0; })
        .forEach(function (c) { main.classList.remove(c); });
      main.classList.add('showing-x-' + token);
    }
    document.body.classList.add('hermes-ext-open');
    mainViews().forEach(function (v) {
      v.classList.toggle('hermes-ext-visible', v.id === id);
    });
    try {
      if (typeof _syncMobileSidebarPanelFromMainView === 'function') {
        _syncMobileSidebarPanelFromMainView();
      }
    } catch (e) {}
    var title = q('appTitlebarTitle');
    if (title) title.textContent = id === 'mainChannels' ? '消息渠道' : '知识库';
  }

  function restoreNative() {
    var main = mainEl();
    if (main) {
      main.classList.remove('hermes-ext-open');
      Array.prototype.slice.call(main.classList)
        .filter(function (c) { return c.indexOf('showing-x-') === 0; })
        .forEach(function (c) { main.classList.remove(c); });
    }
    document.body.classList.remove('hermes-ext-open');
    mainViews().forEach(function (v) { v.classList.remove('hermes-ext-visible'); });
    stopStatusTimer();
  }

  /* Marker views the host's mobile sync looks for; hidden, only used as the
     active-state anchor for `data-panel="x-<token>"`. */
  function ensureTokenViews() {
    var side = document.querySelector('.sidebar');
    if (!side) return;
    ['channels', 'knowledge'].forEach(function (t) {
      if (side.querySelector('.panel-view[data-panel-token="' + t + '"]')) return;
      var d = document.createElement('div');
      d.className = 'panel-view';
      d.setAttribute('data-panel-token', t);
      d.hidden = true;
      side.appendChild(d);
    });
  }

  function railRoot() { return document.querySelector('.rail') || document.querySelector('.sidebar-nav'); }

  /* Desktop rail and the mobile drawer are two separate nav lists in
     index.html (`.rail` / `.sidebar-nav`). Inject into both, with distinct
     ids, or the entries simply do not exist on a phone. */
  function navRoots() {
    var out = [];
    var rail = document.querySelector('.rail');
    if (rail) out.push({ root: rail, ids: { ch: 'chRailBtn', kb: 'kbRailBtn' } });
    var side = document.querySelector('.sidebar-nav');
    if (side) out.push({ root: side, ids: { ch: 'chNavBtn', kb: 'kbNavBtn' } });
    return out;
  }

  function closeDrawer() {
    try { if (typeof closeMobileSidebar === 'function') closeMobileSidebar(); } catch (e) {}
  }

  /* Native Appearance → Sidebar tabs works off [data-panel]; mirror its
     hidden list locally and only reorder when the saved order mentions us. */
  function applyTabPrefs() {
    try {
      var hidden = (typeof _getHiddenTabs === 'function') ? _getHiddenTabs() : [];
      ['x-channels', 'x-knowledge'].forEach(function (id) {
        document.querySelectorAll('[data-panel="' + id + '"]').forEach(function (t) {
          t.classList.toggle('nav-tab-hidden', hidden.indexOf(id) !== -1);
        });
      });
      var order = (typeof _getTabOrder === 'function') ? _getTabOrder() : [];
      if ((order.indexOf('channels') !== -1 || order.indexOf('knowledge') !== -1)
          && typeof _applyTabOrder === 'function') {
        _applyTabOrder(order);
      }
    } catch (e) {}
  }

  /* Route native switchPanel('channels'/'knowledge') to this extension so the
     appearance chips, deep links and last-panel restore all work. */
  function installSwitchBridge() {
    if (window.__hermesExtSwitchBridge) return;
    var orig = window.switchPanel;
    if (typeof orig !== 'function') return;
    window.switchPanel = function (name, opts) {
      if (name === 'channels' || name === 'knowledge') {
        restoreNative();
        showPanel(name === 'channels' ? 'mainChannels' : 'mainKnowledge');
        if (name === 'channels') loadChannels(); else loadKnowledge();
        return Promise.resolve(true);
      }
      restoreNative();
      return orig.apply(this, arguments);
    };
    window.__hermesExtSwitchBridge = true;
  }

  function cloneItem(tpl, id, label, icon, onClick, mobile) {
    /* Build a fresh button instead of a deep clone: cloning the Memory node
       also clones its i18n hooks / label nodes, which made both new entries
       render as「记忆」in the expanded sidebar. */
    var b = document.createElement('button');
    b.type = 'button';
    b.id = id;
    b.className = mobile ? 'nav-tab has-tooltip' : 'rail-btn nav-tab has-tooltip';
    b.innerHTML = icon;
    b.setAttribute('data-tooltip', label);
    b.setAttribute('data-label', label);
    b.setAttribute('aria-label', label);
    b.title = label;
    b.onclick = function (ev) {
      ev.preventDefault(); ev.stopPropagation();
      onClick();
    };
    return b;
  }

  function inject() {
    buildPanel('mainChannels');
    buildPanel('mainKnowledge');
    var roots = navRoots();
    if (!roots.length) return false;

    function bind(entry) {
      var mem = entry.root.querySelector('[data-panel="memory"]');
      if (!mem) return false;
      var chId = entry.ids.ch, kbId = entry.ids.kb;
      var ch = q(chId), kb = q(kbId);
      var wire = function (btn, panel, loader) {
        if (!btn) return;
        btn.onclick = function (ev) {
          ev.preventDefault(); ev.stopPropagation();
          switchPanel(panel); closeDrawer();
        };
      };
      if (ch && kb && ch.previousElementSibling === mem && kb.previousElementSibling === ch) {
        wire(ch, 'channels', null);
        wire(kb, 'knowledge', null);
        return true;
      }
      [chId, kbId].forEach(function (id) { var s = q(id); if (s) s.remove(); });
      var chBtn = cloneItem(mem, chId, '消息渠道', CH_ICON, function () {
        switchPanel('channels'); closeDrawer();
      }, entry.root.classList.contains('sidebar-nav'));
      chBtn.setAttribute('data-panel', 'x-channels');
      mem.parentElement.insertBefore(chBtn, mem.nextSibling);
      var kbBtn = cloneItem(mem, kbId, '知识库', KB_ICON, function () {
        switchPanel('knowledge'); closeDrawer();
      }, entry.root.classList.contains('sidebar-nav'));
      kbBtn.setAttribute('data-panel', 'x-knowledge');
      mem.parentElement.insertBefore(kbBtn, chBtn.nextSibling);
      return true;
    }

    var ready = roots.map(bind).every(Boolean);
    if (ready) applyTabPrefs();

    if (!document.__hermesExtNavBound) {
      document.__hermesExtNavBound = true;
      document.addEventListener('click', function (ev) {
        var b = ev.target.closest && ev.target.closest('.rail-btn, .nav-tab');
        if (!b) return;
        var panel = b.getAttribute('data-panel');
        if (panel === 'channels' || panel === 'knowledge') return;
        restoreNative();
      }, true);
    }
    return ready;
  }

  function openFromHash() {
    var h = (location.hash || '').replace('#', '');
    if (h !== 'channels' && h !== 'knowledge') return;
    var tries = 0;
    var timer = setInterval(function () {
      var btn = document.querySelector('[data-panel="x-' + h + '"]');
      if (btn) {
        clearInterval(timer);
        if (h === 'channels') switchPanel('channels');
        else switchPanel('knowledge');
      } else if (++tries > 40) {
        clearInterval(timer);
      }
    }, 300);
  }

  function boot() {
    installSwitchBridge();
    ensureTokenViews();
    inject();
    openFromHash();
    new MutationObserver(function () { inject(); }).observe(document.body, { childList: true, subtree: true });
    setInterval(inject, 2000);
    document.addEventListener('keydown', function (ev) {
      if (ev.key !== 'Escape') return;
      if (!q('mainKnowledge') || !q('mainKnowledge').classList.contains('hermes-ext-visible')) return;
      var body = q('mainKnowledgeBody');
      if (!body) return;
      if (body.querySelector('.kb-editor')) {
        if (confirm('放弃未保存的修改？')) loadKnowledge();
        return;
      }
      if (body.querySelector('.kb-content')) loadKnowledge();
    });
    try {
      if (window.hermesExt && window.hermesExt.register) window.hermesExt.register('hermes-channels');
    } catch (e) {}
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
