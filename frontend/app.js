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

  var chart = null;

  function escapeHtml(s) {
    const div = document.createElement('div');
    div.textContent = s;
    return div.innerHTML;
  }

  // 左侧菜单与页面切换
  const pageWatchlist = document.getElementById('pageWatchlist');
  const pageAnalysis = document.getElementById('pageAnalysis');
  const navItems = document.querySelectorAll('.sidebar-nav .nav-item');

  function showPage(pageId) {
    pageWatchlist.classList.toggle('active', pageId === 'watchlist');
    pageAnalysis.classList.toggle('active', pageId === 'analysis');
    navItems.forEach(function (el) {
      el.classList.toggle('active', el.getAttribute('data-page') === pageId);
    });
    if (pageId === 'watchlist') loadWatchlist();
  }

  navItems.forEach(function (el) {
    el.addEventListener('click', function () {
      showPage(el.getAttribute('data-page'));
    });
  });

  // 关注股票：加载 / 添加 / 删除
  const watchlistCodeInput = document.getElementById('watchlistCode');
  const watchlistAddBtn = document.getElementById('watchlistAddBtn');
  const watchlistError = document.getElementById('watchlistError');
  const watchlistItems = document.getElementById('watchlistItems');
  const watchlistEmpty = document.getElementById('watchlistEmpty');

  const watchlistNewsSection = document.getElementById('watchlistNewsSection');
  const watchlistNewsHint = document.getElementById('watchlistNewsHint');
  const watchlistNewsLoading = document.getElementById('watchlistNewsLoading');
  const watchlistNewsResult = document.getElementById('watchlistNewsResult');

  function loadWatchlist() {
    watchlistError.hidden = true;
    fetch('/api/watchlist')
      .then(function (res) { return res.json(); })
      .then(function (data) {
        const list = data.watchlist || [];
        watchlistEmpty.hidden = list.length > 0;
        watchlistItems.innerHTML = list.map(function (item) {
          var code = (item && item.code) ? item.code : (typeof item === 'string' ? item : '');
          var name = (item && item.name) ? item.name : '';
          var display = name ? (escapeHtml(name) + ' <span class="code">(' + escapeHtml(code) + ')</span>') : escapeHtml(code);
          return '<li><span class="watchlist-item-label">' + display + '</span>' +
            '<button type="button" class="news-btn" data-code="' + escapeHtml(code) + '">查询资讯</button>' +
            '<button type="button" class="remove-btn" data-code="' + escapeHtml(code) + '">取消关注</button></li>';
        }).join('');
        watchlistItems.querySelectorAll('.remove-btn').forEach(function (btn) {
          btn.addEventListener('click', function () {
            removeFromWatchlist(btn.getAttribute('data-code'));
          });
        });
        watchlistItems.querySelectorAll('.news-btn').forEach(function (btn) {
          btn.addEventListener('click', function () {
            fetchNewsForWatchlist(btn.getAttribute('data-code'));
          });
        });
      })
      .catch(function () {
        watchlistError.textContent = '加载关注列表失败';
        watchlistError.hidden = false;
      });
  }

  const watchlistAiSummarySection = document.getElementById('watchlistAiSummarySection');
  const watchlistAiSummaryLoading = document.getElementById('watchlistAiSummaryLoading');
  const watchlistAiSummaryResult = document.getElementById('watchlistAiSummaryResult');
  const watchlistAiSummaryText = document.getElementById('watchlistAiSummaryText');
  const watchlistAiSummaryCopyBtn = document.getElementById('watchlistAiSummaryCopyBtn');

  function fetchNewsForWatchlist(code) {
    if (!code) return;
    // 公司/行业资讯栏目已去除展示，仅保留在 AI 分析汇总中
    if (watchlistAiSummarySection) watchlistAiSummarySection.hidden = false;
    if (watchlistNewsHint) watchlistNewsHint.hidden = true;
    if (watchlistNewsResult) {
      watchlistNewsResult.hidden = true;
      watchlistNewsResult.innerHTML = '';
    }
    if (watchlistAiSummaryResult) {
      watchlistAiSummaryResult.hidden = true;
      if (watchlistAiSummaryText) watchlistAiSummaryText.textContent = '';
    }
    if (watchlistNewsLoading) watchlistNewsLoading.hidden = false;
    if (watchlistAiSummaryLoading) watchlistAiSummaryLoading.hidden = false;

    function jsonOrThrow(res) {
      return res.json().then(function (data) {
        if (!res.ok) throw new Error(data.detail || data.message || res.statusText);
        return data;
      });
    }

    // 先触发一次「股票分析-查询」：主查询 + 巨潮公告 + 新浪信息，确保数据为最新并写入 DB（任一项失败也继续）
    function toSettled(p) {
      return p.then(function (v) { return { status: 'fulfilled', value: v }; }, function (e) { return { status: 'rejected', reason: e }; });
    }
    var refreshStock = toSettled(fetch('/api/stock?code=' + encodeURIComponent(code)).then(jsonOrThrow));
    var refreshCninfo = toSettled(fetch('/api/stock/cninfo_extended?code=' + encodeURIComponent(code) + '&months=3').then(jsonOrThrow));
    var refreshSina = toSettled(fetch('/api/stock/sina_info?code=' + encodeURIComponent(code)).then(jsonOrThrow));

    Promise.all([refreshStock, refreshCninfo, refreshSina])
      .then(function () {
        // 刷新完成后，再拉取数据库中的资讯与 AI 汇总
        var newsPromise = fetch('/api/stock/sina_company_news?code=' + encodeURIComponent(code) + '&limit=100').then(jsonOrThrow);
        var summaryPromise = fetch('/api/stock/ai_summary?code=' + encodeURIComponent(code)).then(jsonOrThrow);
        return Promise.all([newsPromise, summaryPromise]);
      })
      .then(function (results) {
        var newsData = results[0];
        var summaryData = results[1];
        if (watchlistNewsLoading) watchlistNewsLoading.hidden = true;
        if (watchlistAiSummaryLoading) watchlistAiSummaryLoading.hidden = true;

        var companyNews = (newsData && newsData.company_news) ? newsData.company_news : [];
        var displayCode = (newsData && newsData.code) ? newsData.code : code;
        var html = '<p class="watchlist-news-summary">股票 <strong>' + escapeHtml(displayCode) + '</strong>：数据库已保存 ' + companyNews.length + ' 条资讯（以下为文本格式）。</p>';
        if (companyNews.length) {
          html += '<ul class="watchlist-news-ul">';
          companyNews.forEach(function (item) {
            var textLine = (item && item.text_line) ? item.text_line : '';
            var url = (item && item.url) ? item.url : '#';
            var title = (item && item.title) ? item.title : '';
            if (textLine) {
              html += '<li class="watchlist-news-li watchlist-news-text"><span class="watchlist-news-text-line">' + escapeHtml(textLine) + '</span> ';
              html += '<a href="' + escapeHtml(url) + '" target="_blank" rel="noopener" class="watchlist-news-a">打开链接</a></li>';
            } else {
              html += '<li class="watchlist-news-li"><span class="watchlist-news-date">' + escapeHtml(item.news_date || '') + ' </span>' +
                '<a href="' + escapeHtml(url) + '" target="_blank" rel="noopener" class="watchlist-news-a">' + escapeHtml(title) + '</a></li>';
            }
          });
          html += '</ul>';
        } else {
          html += '<p class="watchlist-news-empty">该股票暂无已保存的资讯。请先在「股票分析」页输入该股票代码并查询，系统会自动拉取并保存公司/行业资讯后，再回到此处查看。</p>';
        }
        if (watchlistNewsResult) {
          watchlistNewsResult.innerHTML = html;
          // 公司/行业资讯栏目不展示，不设置 hidden = false
        }

        var summaryText = (summaryData && summaryData.summary_text) ? summaryData.summary_text : '';
        if (watchlistAiSummaryText) watchlistAiSummaryText.textContent = summaryText || '暂无汇总内容';
        if (watchlistAiSummaryResult) {
          watchlistAiSummaryResult.hidden = false;
        }
      })
      .catch(function (err) {
        if (watchlistNewsLoading) watchlistNewsLoading.hidden = true;
        if (watchlistAiSummaryLoading) watchlistAiSummaryLoading.hidden = true;
        if (watchlistNewsResult) {
          watchlistNewsResult.innerHTML = '<p class="watchlist-news-error">读取失败：' + escapeHtml(err.message || '未知错误') + '</p>';
        }
        if (watchlistAiSummaryResult && watchlistAiSummaryText) {
          watchlistAiSummaryText.textContent = '汇总生成失败：' + (err.message || '未知错误');
          watchlistAiSummaryResult.hidden = false;
        }
      });
  }

  if (watchlistAiSummaryCopyBtn && watchlistAiSummaryText) {
    watchlistAiSummaryCopyBtn.addEventListener('click', function () {
      var text = watchlistAiSummaryText.textContent || '';
      if (!text) return;
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () {
          watchlistAiSummaryCopyBtn.textContent = '已复制';
          setTimeout(function () { watchlistAiSummaryCopyBtn.textContent = '复制到剪贴板'; }, 2000);
        }).catch(function () {
          fallbackCopy(text);
        });
      } else {
        fallbackCopy(text);
      }
    });
  }
  function fallbackCopy(text) {
    var ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed';
    ta.style.left = '-9999px';
    document.body.appendChild(ta);
    ta.select();
    try {
      document.execCommand('copy');
      if (watchlistAiSummaryCopyBtn) {
        watchlistAiSummaryCopyBtn.textContent = '已复制';
        setTimeout(function () { watchlistAiSummaryCopyBtn.textContent = '复制到剪贴板'; }, 2000);
      }
    } catch (e) {}
    document.body.removeChild(ta);
  }

  function addToWatchlist(code) {
    code = (code || '').trim();
    if (!code) {
      watchlistError.textContent = '请输入股票代码';
      watchlistError.hidden = false;
      return;
    }
    watchlistError.hidden = true;
    watchlistAddBtn.disabled = true;
    fetch('/api/watchlist', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ code: code })
    })
      .then(function (res) {
        if (!res.ok) return res.json().then(function (e) { throw new Error(e.detail || res.statusText); });
        return res.json();
      })
      .then(function () {
        watchlistCodeInput.value = '';
        loadWatchlist();
      })
      .catch(function (err) {
        watchlistError.textContent = err.message || '添加失败';
        watchlistError.hidden = false;
      })
      .finally(function () { watchlistAddBtn.disabled = false; });
  }

  function removeFromWatchlist(code) {
    if (!code) return;
    fetch('/api/watchlist/' + encodeURIComponent(code), { method: 'DELETE' })
      .then(function (res) {
        if (!res.ok) return res.json().then(function (e) { throw new Error(e.detail || res.statusText); });
        return res.json();
      })
      .then(loadWatchlist)
      .catch(function (err) {
        watchlistError.textContent = err.message || '取消关注失败';
        watchlistError.hidden = false;
      });
  }

  if (watchlistAddBtn && watchlistCodeInput) {
    watchlistAddBtn.addEventListener('click', function () { addToWatchlist(watchlistCodeInput.value); });
    watchlistCodeInput.addEventListener('keydown', function (e) {
      if (e.key === 'Enter') addToWatchlist(watchlistCodeInput.value);
    });
  }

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

    function renderTrend(trend) {
    if (!trend) {
      trendContent.textContent = '暂无趋势分析数据（需有足够日 K 线历史）';
      trendContent.style.minHeight = '3em';
      return;
    }
    trendContent.style.minHeight = '';
    trendContent.textContent = trend.description || `${trend.direction_cn}，斜率 ${trend.slope}，R² ${trend.r2}`;
  }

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

  function renderCninfo(code, months) {
    var el = document.getElementById('cninfoContent');
    if (!el) return;
    months = months || 3;
    el.innerHTML = '<p>加载中...</p>';
    fetch('/api/stock/cninfo_extended?code=' + encodeURIComponent(code) + '&months=' + months)
      .then(function (res) {
        return res.json().then(function (data) {
          if (!res.ok) throw new Error(data.detail || data.message || res.statusText);
          return data;
        });
      })
      .then(function (data) {
        var summary = (data && data.announcements_summary) ? String(data.announcements_summary) : '';
        var announcements = (data && data.announcements) ? data.announcements : [];
        var fulltext = (data && data.fulltext) ? data.fulltext : {};
        var financialOverview = (data && data.financial_overview) ? data.financial_overview : null;
        var blockTrades = (data && data.block_trades) ? data.block_trades : [];
        var financialStatements = (data && data.financial_statements) ? data.financial_statements : {};
        var searchUrl = (data && data.search_url) ? data.search_url : ('https://www.cninfo.com.cn/new/fulltextSearch?notautosubmit=&keyWord=' + encodeURIComponent(data && data.code ? data.code : code));
        var displayCode = (data && data.code) ? data.code : code;

        var html = '<div class="cninfo-container">';
        html += '<p class="cninfo-source">来源：巨潮全文检索 keyWord=' + escapeHtml(displayCode) + '，去年11月19日至今日公告汇总</p>';
        html += '<p class="cninfo-link"><a href="' + escapeHtml(searchUrl) + '" target="_blank" rel="noopener">在巨潮资讯网查看全文检索</a></p>';

        if (Object.keys(financialStatements).length > 0) {
          html += '<div class="cninfo-financial-statements"><h4>主要财务指标</h4><div class="cninfo-financial-grid">';
          var fsItems = [
            { label: '更新日期', value: financialStatements.update_date },
            { label: '每股收益(元)', value: financialStatements.eps },
            { label: '市盈率(PE)', value: financialStatements.pe },
            { label: '市净率(PB)', value: financialStatements.pb },
            { label: '净资产收益率(ROE%)', value: financialStatements.roe },
            { label: '净利润率(%)', value: financialStatements.net_profit_margin }
          ];
          fsItems.forEach(function (it) {
            var v = it.value;
            if (v === undefined || v === null || v === '') v = '-';
            else v = String(v);
            html += '<div class="cninfo-financial-item"><span class="cninfo-financial-label">' + escapeHtml(it.label) + '</span><span class="cninfo-financial-value">' + escapeHtml(v) + '</span></div>';
          });
          html += '</div></div>';
        }

        if (blockTrades.length > 0) {
          html += '<div class="cninfo-block-trades"><h4>大宗交易（近期）</h4><div class="cninfo-bt-table-wrap"><table class="cninfo-bt-table"><thead><tr><th>日期</th><th>成交价</th><th>成交额</th><th>成交量</th><th>说明</th></tr></thead><tbody>';
          blockTrades.forEach(function (bt) {
            var d = (bt && bt.date) ? bt.date : '-';
            var p = (bt && bt.price != null) ? bt.price : '-';
            var amt = (bt && bt.amount != null) ? bt.amount : '-';
            var vol = (bt && bt.volume != null) ? bt.volume : '-';
            var exp = (bt && bt.explanation) ? bt.explanation : '';
            html += '<tr><td>' + escapeHtml(d) + '</td><td>' + escapeHtml(String(p)) + '</td><td>' + escapeHtml(String(amt)) + '</td><td>' + escapeHtml(String(vol)) + '</td><td>' + escapeHtml(exp) + '</td></tr>';
          });
          html += '</tbody></table></div></div>';
        }

        html += '<div class="cninfo-extra-links"><h4>财务报表 / 大宗交易（巨潮全文检索）</h4>';
        html += '<p class="cninfo-extra-desc">更多主要财务指标、利润表、资产负债表、现金流量表（近3年），以及完整大宗交易数据，请在巨潮资讯网全文检索页选择「财务报表」或「大宗交易」标签查看。</p>';
        html += '<p class="cninfo-link"><a href="' + escapeHtml(searchUrl) + '" target="_blank" rel="noopener">打开巨潮全文检索 → 选择「财务报表」或「大宗交易」</a></p></div>';

        if (financialOverview) {
          html += '<div class="cninfo-financial"><h4>财务/行情主要数据</h4><div class="cninfo-financial-grid">';
          var items = [
            { label: '股票名称', value: financialOverview.name },
            { label: '当前价', value: financialOverview.current },
            { label: '今开', value: financialOverview.open },
            { label: '昨收', value: financialOverview.preClose },
            { label: '最高', value: financialOverview.high },
            { label: '最低', value: financialOverview.low },
            { label: '成交量', value: financialOverview.volume },
            { label: '成交额', value: financialOverview.amount },
            { label: '更新时间', value: (financialOverview.date || '') + ' ' + (financialOverview.time || '') }
          ];
          items.forEach(function (it) {
            var v = it.value;
            if (v === undefined || v === null || v === '') v = '-';
            else v = String(v);
            html += '<div class="cninfo-financial-item"><span class="cninfo-financial-label">' + escapeHtml(it.label) + '</span><span class="cninfo-financial-value">' + escapeHtml(v) + '</span></div>';
          });
          html += '</div></div>';
        }

        if (summary) {
          html += '<div class="cninfo-summary"><h4>页面摘要</h4><pre class="cninfo-pre">' + escapeHtml(summary) + '</pre></div>';
        }

        if (announcements.length) {
          html += '<div class="cninfo-announcements"><h4>最新公告（去年11月19日至今日）</h4><ul class="cninfo-ul">';
          announcements.forEach(function (ann) {
            var title = (ann && ann.title) ? ann.title : '';
            var date = (ann && ann.date) ? ann.date : '';
            var url = (ann && ann.url) ? ann.url : '#';
            html += '<li class="cninfo-li"><span class="cninfo-date">' + escapeHtml(date) + '</span> <a href="' + escapeHtml(url) + '" target="_blank" rel="noopener" class="cninfo-a">' + escapeHtml(title) + '</a></li>';
          });
          html += '</ul></div>';
        } else {
          html += '<p class="cninfo-empty">暂无去年11月19日至今日的公告数据，可点击上方链接在巨潮资讯网查看。</p>';
        }

        var sections = [
          { title: '交易/权益变动', key: 'upcoming_trades' },
          { title: '行情信息', key: 'market_info' },
          { title: '大额交易/大宗/增减持', key: 'large_trades' },
          { title: '财务状况/报告披露', key: 'financial_status' }
        ];
        sections.forEach(function (s) {
          if (fulltext[s.key]) {
            html += '<div class="cninfo-section"><h4>' + escapeHtml(s.title) + '</h4><pre class="cninfo-pre">' + escapeHtml(fulltext[s.key]) + '</pre></div>';
          }
        });

        html += '</div>';
        el.innerHTML = html;
      })
      .catch(function (err) {
        var msg = (err && err.message) ? err.message : '未知错误';
        var searchUrl = 'https://www.cninfo.com.cn/new/fulltextSearch?notautosubmit=&keyWord=' + encodeURIComponent(code);
        el.innerHTML = '<p class="cninfo-err">加载巨潮公告失败: ' + escapeHtml(msg) + '</p>' +
          '<p class="cninfo-link"><a href="' + escapeHtml(searchUrl) + '" target="_blank" rel="noopener">在巨潮资讯网查看全文检索</a></p>';
      });
  }

  function renderSinaInfo(code) {
    var el = document.getElementById('sinaInfoContent');
    if (!el) return;
    el.innerHTML = '<p>加载中...</p>';
    fetch('/api/stock/sina_info?code=' + encodeURIComponent(code))
      .then(function (res) {
        return res.json().then(function (data) {
          if (!res.ok) throw new Error(data.detail || data.message || res.statusText);
          return data;
        });
      })
      .then(function (data) {
        var c = (data && data.code) ? data.code : code;
        var prefix = (String(c).slice(0, 1) === '6') ? 'sh' : 'sz';
        var pageUrl = (data && data.page_url) ? data.page_url : ('https://finance.sina.com.cn/realstock/company/' + prefix + c + '/nc.shtml');
        var moneyflowUrl = (data && data.moneyflow_url) ? data.moneyflow_url : '';
        var companyNews = (data && data.company_news) ? data.company_news : [];
        var financialSummary = (data && data.financial_summary) ? data.financial_summary : {};
        var fundFlowNote = (data && data.fund_flow_note) ? data.fund_flow_note : '';
        var fundFlow = (data && data.fund_flow) ? data.fund_flow : [];
        var moneyflowSections = (data && data.moneyflow_sections) ? data.moneyflow_sections : [];
        var fundFlowCompass = (data && data.fund_flow_compass) ? data.fund_flow_compass : null;
        var fundInflowTrend = (data && data.fund_inflow_trend) ? data.fund_inflow_trend : [];

        var html = '<div class="sina-info-container">';
        html += '<p class="sina-info-link"><a href="' + escapeHtml(pageUrl) + '" target="_blank" rel="noopener">在新浪财经查看该股</a></p>';

        if (companyNews.length) {
          html += '<div class="sina-info-news"><h4>公司/行业资讯</h4><ul class="sina-info-ul">';
          companyNews.forEach(function (item) {
            var title = (item && item.title) ? item.title : '';
            var url = (item && item.url) ? item.url : pageUrl;
            var date = (item && item.date) ? item.date : '';
            html += '<li class="sina-info-li"><span class="sina-info-date">' + (date ? escapeHtml(date) + ' ' : '') + '</span><a href="' + escapeHtml(url) + '" target="_blank" rel="noopener" class="sina-info-a">' + escapeHtml(title) + '</a></li>';
          });
          html += '</ul></div>';
        } else {
          html += '<p class="sina-info-empty">暂无公司/行业资讯，请到新浪财经个股页查看。</p>';
        }

        html += '<div class="sina-info-fund"><h4>主力/散户资金流向</h4>';
        if (fundFlow.length) {
          html += '<div class="sina-info-table-wrap"><table class="sina-info-table sina-info-fund-table"><thead><tr>';
          html += '<th>类型</th><th>主力买入</th><th>主力卖出</th><th>散户买入</th><th>散户卖出</th></tr></thead><tbody>';
          fundFlow.forEach(function (row) {
            html += '<tr><td class="sina-info-name">' + escapeHtml(row.label || '') + '</td>';
            html += '<td>' + escapeHtml(row.main_buy || '—') + '</td><td>' + escapeHtml(row.main_sell || '—') + '</td>';
            html += '<td>' + escapeHtml(row.retail_buy || '—') + '</td><td>' + escapeHtml(row.retail_sell || '—') + '</td></tr>';
          });
          html += '</tbody></table></div>';
        }
        if (fundFlowCompass) {
          html += '<div class="sina-info-compass"><h4>主力罗盘（数据来源：新浪资金流入趋势接口）</h4>';
          html += '<div class="sina-info-table-wrap"><table class="sina-info-table sina-info-compass-table"><tbody>';
          var compassRows = [
            { label: '日期', value: fundFlowCompass.date },
            { label: '最新价', value: fundFlowCompass.trade != null ? fundFlowCompass.trade : '—' },
            { label: '涨跌幅(%)', value: fundFlowCompass.changeratio_pct != null ? fundFlowCompass.changeratio_pct + '%' : '—' },
            { label: '换手率(%)', value: fundFlowCompass.turnover_pct != null ? fundFlowCompass.turnover_pct + '%' : '—' },
            { label: '净流入(万)', value: fundFlowCompass.netamount_wan != null ? fundFlowCompass.netamount_wan : '—' },
            { label: '净流入率(%)', value: fundFlowCompass.ratioamount_pct != null ? fundFlowCompass.ratioamount_pct + '%' : '—' },
            { label: '主力净流入(万)', value: fundFlowCompass.r0_net_wan != null ? fundFlowCompass.r0_net_wan : '—' },
            { label: '主力罗盘度(°)', value: fundFlowCompass.r0x_ratio != null ? fundFlowCompass.r0x_ratio + '°' : '—' },
            { label: '散户净流入(万)', value: fundFlowCompass.retail_net_wan != null ? fundFlowCompass.retail_net_wan : '—' }
          ];
          compassRows.forEach(function (row) {
            html += '<tr><td class="sina-info-name">' + escapeHtml(row.label) + '</td><td>' + escapeHtml(String(row.value)) + '</td></tr>';
          });
          html += '</tbody></table></div></div>';
        }
        if (fundInflowTrend.length) {
          html += '<div class="sina-info-trend"><h4>资金流入趋势（近' + fundInflowTrend.length + '日）</h4>';
          html += '<div class="sina-info-table-wrap"><table class="sina-info-table"><thead><tr>';
          html += '<th>日期</th><th>收盘价</th><th>涨跌幅%</th><th>换手率%</th><th>净流入(万)</th><th>净流入率%</th><th>主力净流入(万)</th><th>主力罗盘度</th><th>散户净流入(万)</th></tr></thead><tbody>';
          fundInflowTrend.forEach(function (row) {
            html += '<tr><td>' + escapeHtml(row.date || '—') + '</td><td>' + (row.trade != null ? row.trade : '—') + '</td>';
            html += '<td>' + (row.changeratio_pct != null ? row.changeratio_pct : '—') + '</td><td>' + (row.turnover_pct != null ? row.turnover_pct : '—') + '</td>';
            html += '<td>' + (row.netamount_wan != null ? row.netamount_wan : '—') + '</td><td>' + (row.ratioamount_pct != null ? row.ratioamount_pct : '—') + '</td>';
            html += '<td>' + (row.r0_net_wan != null ? row.r0_net_wan : '—') + '</td><td>' + (row.r0x_ratio != null ? row.r0x_ratio : '—') + '</td>';
            html += '<td>' + (row.retail_net_wan != null ? row.retail_net_wan : '—') + '</td></tr>';
          });
          html += '</tbody></table></div></div>';
        }
        if (fundFlowNote) {
          html += '<p class="sina-info-note">' + escapeHtml(fundFlowNote) + '</p>';
        }
        if (moneyflowUrl) {
          html += '<p class="sina-info-link"><a href="' + escapeHtml(moneyflowUrl) + '" target="_blank" rel="noopener">查看资金流向详情（新浪财经）</a></p>';
        }
        if (moneyflowSections.length) {
          html += '<div class="sina-info-moneyflow-sections"><h4>资金流向详情（主力罗盘 / 走势对照 / 流入趋势 / 阶段主力）</h4>';
          html += '<p class="sina-info-note">以下模块数据在新浪财经资金流向页动态加载，点击对应链接可查看。</p>';
          html += '<ul class="sina-info-sections-ul">';
          moneyflowSections.forEach(function (sec) {
            var title = (sec && sec.title) ? sec.title : '';
            var desc = (sec && sec.desc) ? sec.desc : '';
            var secUrl = (sec && sec.url) ? sec.url : moneyflowUrl;
            html += '<li class="sina-info-section-li"><span class="sina-info-section-title">' + escapeHtml(title) + '</span>';
            html += '<p class="sina-info-section-desc">' + escapeHtml(desc) + '</p>';
            html += '<a href="' + escapeHtml(secUrl) + '" target="_blank" rel="noopener" class="sina-info-a">在新浪财经查看 ' + escapeHtml(title) + '</a></li>';
          });
          html += '</ul></div>';
        }
        html += '</div>';

        if (financialSummary.periods && financialSummary.items && financialSummary.items.length) {
          html += '<div class="sina-info-financial"><h4>财务摘要</h4><div class="sina-info-table-wrap"><table class="sina-info-table"><thead><tr><th>指标</th>';
          (financialSummary.periods || []).forEach(function (p) { html += '<th>' + escapeHtml(p) + '</th>'; });
          html += '</tr></thead><tbody>';
          (financialSummary.items || []).forEach(function (row) {
            html += '<tr><td class="sina-info-name">' + escapeHtml(row.name || '') + '</td>';
            (row.values || []).forEach(function (v) { html += '<td>' + escapeHtml(v || '-') + '</td>'; });
            html += '</tr>';
          });
          html += '</tbody></table></div></div>';
        } else {
          html += '<p class="sina-info-empty">暂无财务摘要，请到新浪财经个股页查看。</p>';
        }

        html += '</div>';
        el.innerHTML = html;
      })
      .catch(function (err) {
        var msg = (err && err.message) ? err.message : '未知错误';
        var prefix = (String(code).slice(0, 1) === '6') ? 'sh' : 'sz';
        var pageUrl = 'https://finance.sina.com.cn/realstock/company/' + prefix + code + '/nc.shtml';
        el.innerHTML = '<p class="sina-info-err">加载新浪信息失败: ' + escapeHtml(msg) + '</p>' +
          '<p class="sina-info-link"><a href="' + escapeHtml(pageUrl) + '" target="_blank" rel="noopener">在新浪财经查看该股</a></p>';
      });
  }

  function formatFundFlowValue(v) {
    if (v == null || v === '') return '—';
    var n = Number(v);
    if (isNaN(n)) return escapeHtml(String(v));
    if (n >= 1e8) return (n / 1e8).toFixed(2) + '亿';
    if (n >= 1e4) return (n / 1e4).toFixed(2) + '万';
    return String(n);
  }

  function renderIndustryFundFlow() {
    var el = document.getElementById('industryFundFlowContent');
    if (!el) return;
    el.innerHTML = '<p>加载中...</p>';
    fetch('/api/industry_fund_flow')
      .then(function (res) {
        return res.json().then(function (data) {
          if (!res.ok) throw new Error(data.detail || data.message || res.statusText);
          return data;
        });
      })
      .then(function (data) {
        var today = data.today_top10 || [];
        var five = data['5day_top10'] || [];
        var ten = data['10day_top10'] || [];
        var html = '<div class="industry-fund-flow-container">';
        html += '<p class="industry-fund-flow-source"><a href="https://data.eastmoney.com/bkzj/hy.html" target="_blank" rel="noopener">东方财富 · 行业板块资金流向</a></p>';
        html += '<div class="industry-fund-flow-tables">';
        html += '<div class="industry-fund-flow-block"><h4>今日排行 前10</h4><div class="industry-fund-flow-table-wrap"><table class="industry-fund-flow-table"><thead><tr><th>排名</th><th>行业</th><th>最新价</th><th>今日净流入</th><th>今日涨跌幅%</th></tr></thead><tbody>';
        today.forEach(function (row) {
          html += '<tr><td>' + (row.rank || '—') + '</td><td class="industry-name">' + escapeHtml(row.name || '—') + '</td><td>' + (row.price != null ? row.price : '—') + '</td><td>' + formatFundFlowValue(row.net_inflow) + '</td><td>' + (row.change_pct != null ? row.change_pct + '%' : '—') + '</td></tr>';
        });
        html += '</tbody></table></div></div>';
        html += '<div class="industry-fund-flow-block"><h4>5日排行 前10</h4><div class="industry-fund-flow-table-wrap"><table class="industry-fund-flow-table"><thead><tr><th>排名</th><th>行业</th><th>最新价</th><th>5日净流入</th><th>今日涨跌幅%</th></tr></thead><tbody>';
        five.forEach(function (row) {
          html += '<tr><td>' + (row.rank || '—') + '</td><td class="industry-name">' + escapeHtml(row.name || '—') + '</td><td>' + (row.price != null ? row.price : '—') + '</td><td>' + formatFundFlowValue(row.net_inflow) + '</td><td>' + (row.change_pct != null ? row.change_pct + '%' : '—') + '</td></tr>';
        });
        html += '</tbody></table></div></div>';
        html += '<div class="industry-fund-flow-block"><h4>10日排行 前10</h4><div class="industry-fund-flow-table-wrap"><table class="industry-fund-flow-table"><thead><tr><th>排名</th><th>行业</th><th>最新价</th><th>10日净流入</th><th>今日涨跌幅%</th></tr></thead><tbody>';
        ten.forEach(function (row) {
          html += '<tr><td>' + (row.rank || '—') + '</td><td class="industry-name">' + escapeHtml(row.name || '—') + '</td><td>' + (row.price != null ? row.price : '—') + '</td><td>' + formatFundFlowValue(row.net_inflow) + '</td><td>' + (row.change_pct != null ? row.change_pct + '%' : '—') + '</td></tr>';
        });
        html += '</tbody></table></div></div>';
        html += '</div></div>';
        el.innerHTML = html;
      })
      .catch(function (err) {
        var msg = (err && err.message) ? err.message : '未知错误';
        el.innerHTML = '<p class="industry-fund-flow-err">加载行业资金流失败: ' + escapeHtml(msg) + '</p>' +
          '<p><a href="https://data.eastmoney.com/bkzj/hy.html" target="_blank" rel="noopener">在东方财富查看行业资金流</a></p>';
      });
  }

  function formatChangePct(pct) {
    if (pct == null || pct === '') return { text: '—', cls: '' };
    var n = Number(pct);
    if (isNaN(n)) return { text: escapeHtml(String(pct)), cls: '' };
    var s = (n >= 0 ? '+' : '') + n.toFixed(2) + '%';
    return { text: s, cls: n >= 0 ? 'global-market-up' : 'global-market-down' };
  }

  function formatGlobalMarketVal(val, isChange) {
    if (val == null || val === '') return { text: '—', cls: '' };
    var n = Number(val);
    if (isNaN(n)) return { text: escapeHtml(String(val)), cls: '' };
    var cls = isChange ? (n >= 0 ? 'global-market-up' : 'global-market-down') : '';
    var text = (n >= 0 && isChange ? '+' : '') + (n % 1 === 0 ? String(n) : n.toFixed(2));
    return { text: text, cls: cls };
  }

  function renderGlobalMarket() {
    var el = document.getElementById('globalMarketContent');
    if (!el) return;
    el.innerHTML = '<p>加载中...</p>';
    fetch('/api/global_market')
      .then(function (res) {
        return res.json().then(function (data) {
          if (!res.ok) throw new Error(data.detail || data.message || res.statusText);
          return data;
        });
      })
      .then(function (data) {
        var europe = data.europe || [];
        var us = data.us || [];
        var last5 = data.last_5_days || [];
        var html = '<div class="global-market-container">';
        html += '<p class="global-market-source">来源：新浪财经 hq.sinajs.cn</p>';
        html += '<div class="global-market-tables">';
        html += '<div class="global-market-block"><h4>欧洲</h4><div class="global-market-table-wrap"><table class="global-market-table"><thead><tr><th>名称</th><th>最新</th><th>涨跌</th><th>涨跌幅</th></tr></thead><tbody>';
        europe.forEach(function (row) {
          var p = formatGlobalMarketVal(row.price, false);
          var c = formatGlobalMarketVal(row.change, true);
          var cp = formatChangePct(row.change_pct);
          html += '<tr><td class="global-market-name">' + escapeHtml(row.name || row.code || '—') + '</td><td class="' + p.cls + '">' + p.text + '</td><td class="' + c.cls + '">' + c.text + '</td><td class="' + cp.cls + '">' + cp.text + '</td></tr>';
        });
        html += '</tbody></table></div></div>';
        html += '<div class="global-market-block"><h4>美国</h4><div class="global-market-table-wrap"><table class="global-market-table"><thead><tr><th>名称</th><th>最新</th><th>涨跌</th><th>涨跌幅</th></tr></thead><tbody>';
        us.forEach(function (row) {
          var p = formatGlobalMarketVal(row.price, false);
          var c = formatGlobalMarketVal(row.change, true);
          var cp = formatChangePct(row.change_pct);
          html += '<tr><td class="global-market-name">' + escapeHtml(row.name || row.code || '—') + '</td><td class="' + p.cls + '">' + p.text + '</td><td class="' + c.cls + '">' + c.text + '</td><td class="' + cp.cls + '">' + cp.text + '</td></tr>';
        });
        html += '</tbody></table></div></div>';
        html += '</div>';
        if (last5.length > 0) {
          html += '<div class="global-market-5d"><h4>近5日收盘价（按日期）</h4>';
          if (last5.length === 1) {
            html += '<p class="global-market-5d-hint">以下为当日实时价作为收盘参考，历史日线数据暂无时仅显示今日。</p>';
          }
          last5.forEach(function (item) {
            var date = item.date || '—';
            var closes = item.closes || {};
            var names = Object.keys(closes).sort();
            if (names.length === 0) return;
            html += '<div class="global-market-5d-day"><span class="global-market-5d-date">' + escapeHtml(date) + '</span><ul class="global-market-5d-list">';
            names.forEach(function (name) {
              var close = closes[name];
              var val = (close != null && close !== '') ? (Number(close) % 1 === 0 ? String(close) : Number(close).toFixed(2)) : '—';
              html += '<li><span class="global-market-5d-name">' + escapeHtml(name) + '</span><span class="global-market-5d-close">' + val + '</span></li>';
            });
            html += '</ul></div>';
          });
          html += '</div>';
        } else {
          html += '<p class="global-market-5d-empty">暂无近5日收盘价数据</p>';
        }
        html += '</div>';
        if (europe.length === 0 && us.length === 0 && last5.length === 0) {
          html = '<p class="global-market-err">暂无数据</p>';
        }
        el.innerHTML = html;
      })
      .catch(function (err) {
        var msg = (err && err.message) ? err.message : '未知错误';
        el.innerHTML = '<p class="global-market-err">加载欧美行情失败: ' + escapeHtml(msg) + '</p>';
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
        renderSinaInfo(data.code || code);
        renderIndustryFundFlow();
        renderGlobalMarket();
        setTimeout(() => { if (chart) chart.resize(); }, 100);
      })
      .catch(err => { showError(err.message || '请求失败'); })
      .finally(() => { setLoading(false); });
  }

  queryBtn.addEventListener('click', onQuery);
  stockCodeInput.addEventListener('keydown', e => { if (e.key === 'Enter') onQuery(); });
  window.addEventListener('resize', () => { if (chart) chart.resize(); });
})();