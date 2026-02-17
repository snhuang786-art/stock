(function () {
  const stockCodeInput = document.getElementById('stockCode');
  const queryBtn = document.getElementById('queryBtn');
  const errorEl = document.getElementById('error');
  const loadingEl = document.getElementById('loading');
  const mainEl = document.getElementById('main');
  const realtimeTitle = document.getElementById('realtimeTitle');
  const realtimeContent = document.getElementById('realtimeContent');
  const trendContent = document.getElementById('trendContent');
  const chartEl = document.getElementById('chart');
  const newsLoading = document.getElementById('newsLoading');
  const newsContent = document.getElementById('newsContent');
  const cninfoDiv = document.getElementById('cninfoContent');

  function showError(msg) {
    errorEl.textContent = msg;
    errorEl.hidden = false;
    mainEl.hidden = true;
  }

  function hideError() {
    errorEl.hidden = true;
  }

  function setLoading(on) {
    loadingEl.hidden = !on;
    queryBtn.disabled = on;
  }

  function escapeHtml(s) {
    const div = document.createElement('div');
    div.textContent = s;
    return div.innerHTML;
  }

  function renderRealtime(data, name) {
    realtimeTitle.textContent = name ? name + ' - 实时行情' : '实时行情';
    const items = [
      { label: '当前价', value: data.current },
      { label: '今开', value: data.open },
      { label: '昨收', value: data.preClose },
      { label: '最高', value: data.high },
      { label: '最低', value: data.low },
      { label: '成交量', value: data.volume },
      { label: '成交额', value: data.amount },
      { label: '更新时间', value: (data.date || '') + ' ' + (data.time || '') },
    ];
    realtimeContent.innerHTML = items.map(item => {
      const cls = '';
      return `<div class="realtime-item"><span class="label">${escapeHtml(item.label)}</span><span class="value${cls}">${escapeHtml(String(item.value ?? '-'))}</span></div>`;
    }).join('');
  }

  function formatNewsText(newsList) {
    if (!newsList || newsList.length === 0) return '暂无相关新闻与公告';
    const lines = [];
    newsList.forEach(item => {
      const src = item.source || '';
      const date = item.date || '';
      const title = item.title || '';
      const url = item.url || '';
      lines.push(`[${src}] ${date}\n${title}${url ? '\n' + url : ''}`);
    });
    return lines.join('\n\n');
  }

  function renderNews(code, name) {
    newsContent.value = '';
    newsLoading.hidden = false;
    let q = 'code=' + encodeURIComponent(code);
    if (name) q += '&name=' + encodeURIComponent(name);
    fetch('/api/stock/news?' + q)
      .then(res => {
        if (!res.ok) return res.json().then(e => { throw new Error(e.detail || res.statusText); });
        return res.json();
      })
      .then(data => {
        newsContent.value = formatNewsText(data.news || []);
      })
      .catch(() => {
        newsContent.value = '加载新闻失败，请稍后重试';
      })
      .finally(() => {
        newsLoading.hidden = true;
      });
  }

  function renderCninfo(code) {
    if (!cninfoDiv) return;
    cninfoDiv.innerHTML = '加载中...';
    fetch('/api/stock/cninfo?code=' + encodeURIComponent(code))
      .then(res => {
        if (!res.ok) return res.json().then(e => { throw new Error(e.detail || res.statusText); });
        return res.json();
      })
      .then(data => {
        const html = data.announcements_html || '';
        const safe = html.replace(/<script[\s\S]*?<\/script>/gi, '');
        // Strip HTML tags to plain text summary
        const temp = document.createElement('div');
        temp.innerHTML = safe;
        const plain = temp.innerText || temp.textContent || '';
        cninfoDiv.textContent = plain.trim();
      })
      .catch(err => {
        cninfoDiv.innerHTML = `<p style="color:red;">加载巨潮公告失败: ${err.message || '未知错误'}</p>`;
      });
  }

  function renderTrend(trend) {
    if (!trend) {
      trendContent.textContent = '暂无趋势分析数据（需有足够日 K 线历史）';
      trendContent.style.minHeight = '3em';
      return;
    }
    trendContent.style.minHeight = '';
    trendContent.textContent = trend.description || `${trend.direction_cn}，斜率 ${trend.slope}，R² ${trend.r2}`;
  }

  let chart = null;
  function renderChart(history) {
    if (!chart) chart = echarts.init(chartEl);
    if (!history || history.length === 0) {
      chart.setOption({ title: { text: '暂无K线数据', left: 'center', top: 'center' } }, true);
      setTimeout(() => { if (chart) chart.resize(); }, 50);
      return;
    }
    const dates = history.map(d => d.date);
    const ohlc = history.map(d => [d.open, d.close, d.low, d.high]);
    const vols = history.map(d => d.volume);
    const option = {
      animation: false,
      tooltip: { trigger: 'axis', axisPointer: { type: 'cross' } },
      legend: { data: ['K线', '成交量'], top: 0 },
      grid: [
        { left: '10%', right: '8%', top: '15%', height: '50%' },
        { left: '10%', right: '8%', top: '72%', height: '18%' },
      ],
      xAxis: [
        { type: 'category', data: dates, gridIndex: 0 },
        { type: 'category', data: dates, gridIndex: 1, axisLabel: { show: false } },
      ],
      yAxis: [
        { type: 'value', scale: true, gridIndex: 0 },
        { type: 'value', gridIndex: 1 },
      ],
      dataZoom: [
        { type: 'inside', xAxisIndex: [0, 1], start: 0, end: 100 },
        { type: 'slider', xAxisIndex: [0, 1], start: 0, end: 100, bottom: 8 },
      ],
      series: [
        {
          name: 'K线',
          type: 'candlestick',
          data: ohlc,
          xAxisIndex: 0,
          yAxisIndex: 0,
          itemStyle: { color: '#ef5350', color0: '#26a69a', borderColor: '#ef5350', borderColor0: '#26a69a' },
        },
        {
          name: '成交量',
          type: 'bar',
          data: vols,
          xAxisIndex: 1,
          yAxisIndex: 1,
          itemStyle: { color: params => {
            const d = history[params.dataIndex];
            return d && d.close >= d.open ? '#ef5350' : '#26a69a';
          } },
        },
      ],
    };
    // 加入移动平均线（如果有）
    ['ma5', 'ma10', 'ma20', 'ma30'].forEach((key, i) => {
      const values = history.map(d => d[key] ?? null);
      if (values.some(v => v != null)) {
        option.series.push({
          name: key.toUpperCase(),
          type: 'line',
          data: values,
          xAxisIndex: 0,
          yAxisIndex: 0,
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 1.5, color: ['#58a6ff','#f0883e','#3fb950','#a371f7'][i] },
        });
      }
    });
    chart.setOption(option, true);
    setTimeout(() => { if (chart) chart.resize(); }, 50);
  }

function renderCninfo(code) {
    if (!cninfoDiv) return;
    cninfoDiv.innerHTML = '<p>加载中...</p>';
    fetch('/api/stock/cninfo_extended?code=' + encodeURIComponent(code))
        .then(res => {
            if (!res.ok) return res.json().then(e => { throw new Error(e.detail || res.statusText); });
            return res.json();
        })
        .then(data => {
            let html = '<div class="cninfo-container">';

            // 摘要
            if (data.announcements_summary) {
                html += `<div class="cninfo-summary"><h4>页面摘要</h4>
                         <pre style="white-space:pre-wrap;background:#f5f5f5;padding:8px;border-radius:4px;">${escapeHtml(data.announcements_summary)}</pre></div>`;
            }

            // 公告列表
            if (data.announcements && data.announcements.length) {
                html += '<div class="cninfo-announcements"><h4>最新公告</h4><ul style="list-style:none;padding:0;">';
                data.announcements.forEach(ann => {
                    html += `<li style="padding:8px 0;border-bottom:1px solid #eee;">
                              <div style="color:#666;font-size:12px;margin-bottom:4px;">${escapeHtml(ann.date)}</div>
                              <a href="${ann.url}" target="_blank" style="color:#0066cc;text-decoration:none;">${escapeHtml(ann.title)}</a>
                            </li>`;
                });
                html += '</ul></div>';
            } else {
                html += '<p style="color:#999;">暂无公告数据</p>';
            }

            // Fulltext 细节
            const ft = data.fulltext || {};
            const sections = [
                {title:'未来交易信息', key:'upcoming_trades'},
                {title:'行情信息', key:'market_info'},
                {title:'大额交易提示', key:'large_trades'},
                {title:'财务状态', key:'financial_status'}
            ];
            sections.forEach(s => {
                if (ft[s.key]) {
                    html += `<div class="cninfo-section"><h4>${s.title}</h4>
                             <pre style="white-space:pre-wrap;background:#fafafa;padding:8px;border-radius:4px;">
                             ${escapeHtml(ft[s.key])}</pre></div>`;
                }
            });

            html += '</div>';
            cninfoDiv.innerHTML = html;
        })
        .catch(err => {
            cninfoDiv.innerHTML = `<p style="color:red;">加载巨潮公告失败: ${err.message || '未知错误'}</p>`;
        });
}

  function onQuery() {
    const code = stockCodeInput.value.trim();
    if (!code) { showError('请输入股票代码'); return; }
    hideError();
    setLoading(true);
    fetch('/api/stock?code=' + encodeURIComponent(code))
      .then(res => {
        if (!res.ok) return res.json().then(e => { throw new Error(e.detail || res.statusText); });
        return res.json();
      })
      .then(data => {
        mainEl.hidden = false;
        renderRealtime(data.realtime, data.name || data.code);
        renderTrend(data.trend);
        renderChart(data.history || []);
        renderNews(data.code || code, data.name || '');
        renderCninfo(data.code || code);
        setTimeout(() => { if (chart) chart.resize(); }, 100);
      })
      .catch(err => { showError(err.message || '请求失败'); })
      .finally(() => { setLoading(false); });
  }

  queryBtn.addEventListener('click', onQuery);
  stockCodeInput.addEventListener('keydown', e => { if (e.key === 'Enter') onQuery(); });
  window.addEventListener('resize', () => { if (chart) chart.resize(); });
})();