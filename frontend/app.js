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

  function renderRealtime(data, name) {
    realtimeTitle.textContent = name ? name + ' - 实时行情' : '实时行情';
    const preClose = data.preClose;
    const current = data.current;
    const isNum = typeof current === 'number';
    const change = isNum && preClose ? ((current - preClose) / preClose * 100) : null;

    const items = [
      { label: '当前价', value: current, cls: change != null ? (change >= 0 ? 'up' : 'down') : '' },
      { label: '今开', value: data.open },
      { label: '昨收', value: data.preClose },
      { label: '最高', value: data.high },
      { label: '最低', value: data.low },
      { label: '涨跌幅', value: change != null ? change.toFixed(2) + '%' : '-', cls: change != null ? (change >= 0 ? 'up' : 'down') : '' },
      { label: '成交量', value: data.volume },
      { label: '成交额', value: data.amount },
      { label: '更新时间', value: (data.date || '') + ' ' + (data.time || '') },
    ];

    realtimeContent.innerHTML = items.map(function (item) {
      const cls = item.cls ? ' ' + item.cls : '';
      return '<div class="realtime-item"><span class="label">' + escapeHtml(item.label) + '</span><span class="value' + cls + '">' + escapeHtml(String(item.value ?? '-')) + '</span></div>';
    }).join('');
  }

  function formatNewsText(newsList) {
    if (!newsList || newsList.length === 0) return '暂无相关新闻与公告。';
    var lines = [];
    newsList.forEach(function (item, i) {
      var source = item.source || '';
      var date = item.date || '';
      var title = item.title || '';
      var url = item.url || '';
      lines.push('[' + source + '] ' + date + '\n' + title + (url ? '\n' + url : '') + '\n');
    });
    return lines.join('\n');
  }

  function renderNews(code, name) {
    newsContent.value = '';
    newsLoading.hidden = false;
    var q = 'code=' + encodeURIComponent(code);
    if (name) q += '&name=' + encodeURIComponent(name);
    fetch('/api/stock/news?' + q)
      .then(function (res) {
        if (!res.ok) return res.json().then(function (e) { throw new Error(e.detail || res.statusText); });
        return res.json();
      })
      .then(function (data) {
        newsContent.value = formatNewsText(data.news || []);
      })
      .catch(function () {
        newsContent.value = '加载新闻失败，请稍后重试。';
      })
      .finally(function () {
        newsLoading.hidden = true;
      });
  }

  function renderTrend(trend) {
    if (!trend) {
      trendContent.textContent = '暂无趋势分析数据（需有足够日 K 线历史）。';
      trendContent.style.minHeight = '3em';
      return;
    }
    trendContent.style.minHeight = '';
    trendContent.textContent = trend.description || (trend.direction_cn + '，斜率 ' + trend.slope + '，R² ' + trend.r2);
  }

  function escapeHtml(s) {
    const div = document.createElement('div');
    div.textContent = s;
    return div.innerHTML;
  }

  let chart = null;

  function renderChart(history) {
    if (!chart) chart = echarts.init(chartEl);
    if (!history || history.length === 0) {
      chart.setOption({ title: { text: '暂无K线数据', left: 'center', top: 'center', textStyle: { fontSize: 14 } } }, true);
      setTimeout(function () { if (chart) chart.resize(); }, 50);
      return;
    }

    const dates = history.map(function (d) { return d.date; });
    const ohlc = history.map(function (d) { return [d.open, d.close, d.low, d.high]; });
    const vols = history.map(function (d) { return d.volume; });

    const option = {
      animation: false,
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
      },
      legend: { data: ['K线', '成交量', 'MA5', 'MA10', 'MA20', 'MA30'], top: 0 },
      grid: [
        { left: '10%', right: '8%', top: '15%', height: '50%' },
        { left: '10%', right: '8%', top: '72%', height: '18%' },
      ],
      xAxis: [
        { type: 'category', data: dates, gridIndex: 0, axisLabel: { formatter: function (v) { return v ? v.slice(5) : v; } } },
        { type: 'category', data: dates, gridIndex: 1, axisLabel: { show: false } },
      ],
      yAxis: [
        { type: 'value', scale: true, gridIndex: 0, splitLine: { show: false } },
        { type: 'value', gridIndex: 1, splitLine: { show: false } },
      ],
      dataZoom: [
        { type: 'inside', xAxisIndex: [0, 1], start: 50, end: 100 },
        { type: 'slider', xAxisIndex: [0, 1], start: 50, end: 100, bottom: 8 },
      ],
      series: [
        {
          name: 'K线',
          type: 'candlestick',
          data: ohlc,
          xAxisIndex: 0,
          yAxisIndex: 0,
          itemStyle: {
            color: '#ef5350',
            color0: '#26a69a',
            borderColor: '#ef5350',
            borderColor0: '#26a69a',
          },
        },
        {
          name: '成交量',
          type: 'bar',
          data: vols,
          xAxisIndex: 1,
          yAxisIndex: 1,
          itemStyle: {
            color: function (params) {
              var d = history[params.dataIndex];
              return d && d.close >= d.open ? '#ef5350' : '#26a69a';
            },
          },
        },
      ],
    };

    var maNames = ['MA5', 'MA10', 'MA20', 'MA30'];
    var maColors = ['#58a6ff', '#f0883e', '#3fb950', '#a371f7'];
    maNames.forEach(function (name, i) {
      var key = name.toLowerCase();
      var values = history.map(function (d) { return d[key] != null ? d[key] : null; });
      if (values.some(function (v) { return v != null; })) {
        option.series.push({
          name: name,
          type: 'line',
          data: values,
          xAxisIndex: 0,
          yAxisIndex: 0,
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 1.5, color: maColors[i] },
        });
      }
    });

    chart.setOption(option, true);
    setTimeout(function () { if (chart) chart.resize(); }, 50);
  }

  function onQuery() {
    var code = stockCodeInput.value.trim();
    if (!code) {
      showError('请输入股票代码');
      return;
    }
    hideError();
    setLoading(true);
    fetch('/api/stock?code=' + encodeURIComponent(code))
      .then(function (res) {
        if (!res.ok) return res.json().then(function (e) { throw new Error(e.detail || res.statusText); });
        return res.json();
      })
      .then(function (data) {
        mainEl.hidden = false;
        renderRealtime(data.realtime, data.name || data.code);
        renderTrend(data.trend);
        renderChart(data.history || []);
        renderNews(data.code || stockCodeInput.value.trim(), data.name || '');
        setTimeout(function () {
          if (chart) chart.resize();
        }, 100);
      })
      .catch(function (err) {
        showError(err.message || '请求失败');
      })
      .finally(function () {
        setLoading(false);
      });
  }

  queryBtn.addEventListener('click', onQuery);
  stockCodeInput.addEventListener('keydown', function (e) {
    if (e.key === 'Enter') onQuery();
  });

  window.addEventListener('resize', function () {
    if (chart) chart.resize();
  });
})();
