/* ═══════════════════════════════════════════════════════
   MBBar – AI Stock Analysis Dashboard
   Client-side logic: form submit, SSE streaming, rendering
═══════════════════════════════════════════════════════ */

/* ── State ──────────────────────────────────────────── */
let currentTicker = null;
let currentResult = null;
let currentEventSource = null;

/* ── Element refs ───────────────────────────────────── */
const $ = id => document.getElementById(id);
const $f = sel => document.querySelector(sel);
const $$ = sel => document.querySelectorAll(sel);

/* ── DOM ready ──────────────────────────────────────── */
document.addEventListener('DOMContentLoaded', () => {
  $('analyzeForm').addEventListener('submit', e => {
    e.preventDefault();
    const ticker = $('tickerInput').value.trim().toUpperCase();
    if (ticker) startAnalysis(ticker);
  });

  $$('.qt-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      $('tickerInput').value = btn.dataset.ticker;
      startAnalysis(btn.dataset.ticker);
    });
  });

  $$('.tab-btn').forEach(btn => {
    btn.addEventListener('click', () => switchTab(btn.dataset.tab));
  });

  $$('.period-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      $$('.period-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      if (currentTicker) fetchAndRenderChart(currentTicker, btn.dataset.period);
    });
  });
});

/* ── Analysis flow ──────────────────────────────────── */
function startAnalysis(ticker) {
  currentTicker = ticker;

  // Close any existing SSE connection
  if (currentEventSource) {
    currentEventSource.close();
    currentEventSource = null;
  }

  $('analyzeBtn').disabled = true;
  $('tickerInput').value = ticker;

  setSection('progress');
  $('progressTicker').textContent = ticker;
  $('progressBar').style.width = '5%';
  $('progressLog').innerHTML = '';

  addLog('info', `Starting analysis for ${ticker}…`);

  fetch('/api/analyze', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ticker }),
  })
    .then(r => r.json())
    .then(({ job_id, error }) => {
      if (error) throw new Error(error);
      openSSE(job_id);
    })
    .catch(err => showError(err.message));
}

function openSSE(jobId) {
  const es = new EventSource(`/api/stream/${jobId}`);
  currentEventSource = es;

  const progressSteps = { 1: 15, 2: 30, 3: 50, 4: 65, 5: 80, 6: 95 };

  es.onmessage = e => {
    let data;
    try { data = JSON.parse(e.data); } catch { return; }

    switch (data.type) {
      case 'progress':
        if (data.data) {
          const pct = progressSteps[data.data.step] || 50;
          $('progressBar').style.width = pct + '%';
        }
        addLog('info', data.message);
        break;

      case 'tool_call':
        addLog('tool', `🔧 ${data.message}`);
        if (data.data) {
          const pct = progressSteps[data.data.step] || 50;
          $('progressBar').style.width = pct + '%';
        }
        break;

      case 'tool_result':
        addLog('info', `✓ ${data.message}`);
        break;

      case 'done':
        $('progressBar').style.width = '100%';
        es.close();
        currentEventSource = null;
        $('analyzeBtn').disabled = false;
        setTimeout(() => renderResults(data.result), 300);
        break;

      case 'error':
        es.close();
        currentEventSource = null;
        showError(data.message);
        break;

      case 'ping':
        break; // keepalive
    }
  };

  es.onerror = () => {
    es.close();
    currentEventSource = null;
    // Fall back to polling
    pollStatus(jobId);
  };
}

function pollStatus(jobId, attempts = 0) {
  if (attempts > 120) { showError('Analysis timed out.'); return; }
  fetch(`/api/status/${jobId}`)
    .then(r => r.json())
    .then(({ status, result }) => {
      if (status === 'done') {
        $('analyzeBtn').disabled = false;
        renderResults(result);
      } else if (status === 'error') {
        showError(result?.error || 'Analysis failed.');
      } else {
        setTimeout(() => pollStatus(jobId, attempts + 1), 3000);
      }
    })
    .catch(() => setTimeout(() => pollStatus(jobId, attempts + 1), 5000));
}

/* ── Render results ──────────────────────────────────── */
function renderResults(data) {
  currentResult = data;

  if (data.error && !data.overall_rating) {
    showError(data.error);
    return;
  }

  setSection('results');

  // Header
  $('resTicker').textContent = data.ticker || currentTicker;
  $('resCompany').textContent = data.company_name || '';

  const price = data.current_price;
  $('resPrice').textContent = price ? `$${fmtNum(price)}` : '—';

  // Price change
  const change = data.fundamental_analysis?.key_metrics?.change_percent
    || data.technical_analysis?.change_percent;
  if (change && change !== 'N/A') {
    const pct = parseFloat(change);
    const el = $('resPriceChange');
    el.textContent = `${pct >= 0 ? '+' : ''}${pct.toFixed(2)}% today`;
    el.className = 'res-price-change ' + (pct >= 0 ? 'up' : 'down');
  }

  // Overall rating badge
  renderOverallBadge(data.overall_rating, data.overall_score);

  // Executive summary
  $('resSummary').textContent = data.executive_summary || '';

  // Strategy cards
  renderSwingCard(data.swing_trade);
  renderLeapsCard(data.leaps);
  renderLTCard(data.long_term_hold);

  // Tabs
  renderFundamentals(data.fundamental_analysis);
  renderTechnical(data.technical_analysis);
  renderNewsSentiment(data.news_sentiment, data._news_articles);
  renderSECFilings(data.sec_filing_highlights || data.fundamental_analysis?.sec_filing_highlights);
  renderOptionsTab(data._options_data);

  // Chart – fetch fresh price history
  fetchAndRenderChart(data.ticker || currentTicker, '6mo');

  // Default tab
  switchTab('chart');
}

function renderOverallBadge(rating, score) {
  const el = $('overallRatingBadge');
  const r = (rating || 'NEUTRAL').toUpperCase();
  const score_str = score ? ` (${score}/10)` : '';
  el.textContent = `Overall: ${r}${score_str}`;
  el.className = 'overall-badge ' + ratingClass(r);
}

function renderSwingCard(d) {
  if (!d) return;
  applyRating($('swingRating'), d.rating);
  setText('swingShares', d.shares_strategy);
  setText('swingOptions', d.options_strategy);
  setText('swingEntry', d.entry_price);
  setText('swingTarget', d.target_price);
  setText('swingStop', d.stop_loss);
  setText('swingRR', d.risk_reward);
  setText('swingRationale', d.rationale);
  renderList($('swingRisks'), d.risks, 'risk');
}

function renderLeapsCard(d) {
  if (!d) return;
  applyRating($('leapsRating'), d.rating);
  setText('leapsStrategy', d.strategy);
  setText('leapsStrike', d.recommended_strike);
  setText('leapsExpiry', d.recommended_expiry);
  setText('leapsDelta', d.delta_guidance);
  setText('leapsIV', d.iv_assessment);
  setText('leapsRationale', d.rationale);
  renderList($('leapsRisks'), d.risks, 'risk');
}

function renderLTCard(d) {
  if (!d) return;
  applyRating($('ltRating'), d.rating);
  setText('ltStrategy', d.strategy);
  setText('ltThesis', d.investment_thesis);
  setText('ltValuation', d.valuation);
  setText('ltRationale', d.rationale);
  renderList($('ltCatalysts'), d.catalysts, 'catalyst');
  renderList($('ltRisks'), d.risks, 'risk');
}

function renderFundamentals(fa) {
  const grid = $('fundamentalsGrid');
  grid.innerHTML = '';
  if (!fa) return;

  const km = fa.key_metrics || {};

  // Gather all metrics to display
  const entries = [
    ['P/E Ratio (TTM)', km.pe_ratio || km.pe_ratio_ttm, ''],
    ['Forward P/E',     km.forward_pe, ''],
    ['PEG Ratio',       km.peg_ratio, 'PEG < 1 = undervalued'],
    ['Price/Book',      km.price_to_book, ''],
    ['Price/Sales',     km.price_to_sales, ''],
    ['EPS (TTM)',       km.eps_ttm, ''],
    ['EPS (Forward)',   km.eps_forward, ''],
    ['Revenue (TTM)',   km.revenue_ttm, ''],
    ['Revenue Growth',  km.revenue_growth_yoy, ''],
    ['Gross Margin',    km.gross_margin, ''],
    ['Operating Margin',km.operating_margin, ''],
    ['Profit Margin',   km.profit_margin, ''],
    ['ROE',             km.return_on_equity, ''],
    ['ROA',             km.return_on_assets, ''],
    ['Debt/Equity',     km.debt_to_equity, ''],
    ['Current Ratio',   km.current_ratio, ''],
    ['Free Cash Flow',  km.free_cash_flow, ''],
    ['Beta',            km.beta, 'Market sensitivity'],
    ['Short Float %',   km.short_float_pct, ''],
    ['Dividend Yield',  km.dividend_yield, ''],
    ['Analyst Rating',  km.analyst_recommendation, ''],
    ['Price Target',    km.analyst_mean_target, ''],
    ['Analyst Count',   km.analyst_count, ''],
    ['Insider Own %',   km.insider_ownership_pct, ''],
    ['Inst Own %',      km.institutional_ownership_pct, ''],
  ];

  // Add strengths / weaknesses
  if (fa.strengths?.length) {
    const card = makeCard('Strengths', fa.strengths.join(' • '), '');
    card.querySelector('.mc-value').className = 'mc-value positive';
    grid.appendChild(card);
  }
  if (fa.weaknesses?.length) {
    const card = makeCard('Weaknesses', fa.weaknesses.join(' • '), '');
    card.querySelector('.mc-value').className = 'mc-value negative';
    grid.appendChild(card);
  }

  entries.forEach(([label, val, sub]) => {
    if (val === undefined || val === null || val === 'N/A' || val === '') return;
    grid.appendChild(makeCard(label, val, sub));
  });
}

function renderTechnical(ta) {
  const grid = $('technicalGrid');
  grid.innerHTML = '';
  if (!ta) return;

  const entries = [
    ['Trend',          ta.trend, ''],
    ['RSI (14)',       ta.rsi_14 || ta.rsi, ta.rsi_signal || ''],
    ['MACD',           ta.macd, ta.macd_trend ? 'Signal: ' + ta.macd_trend : ''],
    ['MACD Signal',    ta.macd_signal, ta.macd_histogram ? 'Hist: ' + ta.macd_histogram : ''],
    ['SMA 20',         ta.sma_20, ''],
    ['SMA 50',         ta.sma_50, ''],
    ['SMA 200',        ta.sma_200, ''],
    ['BB Upper',       ta.bb_upper, ''],
    ['BB Middle',      ta.bb_middle, ''],
    ['BB Lower',       ta.bb_lower, ''],
    ['BB Position',    ta.bb_position, ''],
    ['ATR (14)',       ta.atr_14, 'Average True Range'],
    ['Support',        ta.key_levels?.support, ''],
    ['Resistance',     ta.key_levels?.resistance, ''],
  ];

  if (ta.summary) {
    const card = makeCard('Summary', ta.summary, '');
    card.style.gridColumn = '1 / -1';
    grid.appendChild(card);
  }

  entries.forEach(([label, val, sub]) => {
    if (val === undefined || val === null || val === 'N/A' || val === '') return;
    const card = makeCard(label, val, sub);
    // Color RSI
    if (label === 'RSI (14)') {
      const rsi = parseFloat(val);
      if (!isNaN(rsi)) {
        const v = card.querySelector('.mc-value');
        if (rsi > 70) v.classList.add('negative');
        else if (rsi < 30) v.classList.add('positive');
      }
    }
    grid.appendChild(card);
  });
}

function renderNewsSentiment(ns, articles) {
  const grid = $('newsGrid');
  grid.innerHTML = '';

  // Sentiment summary card at top
  if (ns) {
    const header = document.createElement('div');
    header.style.cssText = 'display:flex;gap:.75rem;margin-bottom:1rem;flex-wrap:wrap;';

    const sentEl = makeCard('Overall Sentiment', ns.overall_sentiment || '—', '');
    if (ns.sentiment_score) {
      const n = parseFloat(ns.sentiment_score);
      const v = sentEl.querySelector('.mc-value');
      if (!isNaN(n)) {
        if (n >= 7) v.classList.add('positive');
        else if (n <= 4) v.classList.add('negative');
        else v.classList.add('neutral');
      }
      sentEl.querySelector('.mc-label').textContent = 'Sentiment Score: ' + ns.sentiment_score + '/10';
    }
    grid.appendChild(sentEl);

    if (ns.key_catalysts?.length) {
      const catEl = makeCard('Upcoming Catalysts', ns.key_catalysts.join('  •  '), '');
      catEl.style.gridColumn = '1 / -1';
      grid.appendChild(catEl);
    }
  }

  // Article list
  if (articles?.length) {
    const wrap = document.createElement('div');
    wrap.className = 'news-grid';
    articles.forEach(a => wrap.appendChild(buildNewsItem(a)));
    grid.appendChild(wrap);
  } else if (ns?.recent_headlines?.length) {
    const wrap = document.createElement('div');
    wrap.className = 'news-grid';
    ns.recent_headlines.forEach(hl => {
      wrap.appendChild(buildNewsItem({ title: hl, source: 'Headline', date: '' }));
    });
    grid.appendChild(wrap);
  }
}

function renderOptionsTab(opts) {
  const grid = $('optionsGrid');
  grid.innerHTML = '';
  if (!opts) return;

  const entries = [
    ['Current Price',     opts.current_price, ''],
    ['Call IV (near ATM)', opts.near_term_call_iv_pct ? opts.near_term_call_iv_pct + '%' : null, ''],
    ['Put IV (near ATM)',  opts.near_term_put_iv_pct ? opts.near_term_put_iv_pct + '%' : null, ''],
    ['Put/Call OI Ratio', opts.put_call_oi_ratio, 'PCR > 1 = bearish sentiment'],
    ['Total Call OI',     opts.total_call_open_interest?.toLocaleString(), ''],
    ['Total Put OI',      opts.total_put_open_interest?.toLocaleString(), ''],
    ['IV Interpretation', opts.iv_interpretation, ''],
    ['Next Expiries',     opts.expiration_dates?.slice(0, 4).join('  |  '), ''],
  ];

  entries.forEach(([label, val, sub]) => {
    if (!val || val === 'N/A') return;
    grid.appendChild(makeCard(label, val, sub));
  });
}

function renderSECFilings(highlights) {
  const grid = $('secGrid');
  grid.innerHTML = '';

  if (!highlights) {
    grid.innerHTML = '<p style="color:var(--text-muted);font-size:.85rem">SEC filing data not available.</p>';
    return;
  }

  if (typeof highlights === 'string') {
    const card = document.createElement('div');
    card.className = 'sec-filing-card';
    card.innerHTML = `<div class="sec-form-badge">ANALYSIS</div><p class="sec-highlights">${escHtml(highlights)}</p>`;
    grid.appendChild(card);
  } else if (Array.isArray(highlights)) {
    highlights.forEach(f => {
      const card = document.createElement('div');
      card.className = 'sec-filing-card';
      card.innerHTML = `
        <div class="sec-form-badge">${escHtml(f.form_type || 'FILING')}</div>
        <div class="sec-date">Filed: ${escHtml(f.filed_date || '—')}</div>
        <p class="sec-highlights">${escHtml((f.key_highlights || '').slice(0, 600))}${
          (f.key_highlights || '').length > 600 ? '…' : ''
        }</p>
        ${f.filing_url ? `<a href="${escHtml(f.filing_url)}" target="_blank" class="sec-link">View full filing ↗</a>` : ''}
      `;
      grid.appendChild(card);
    });
  }
}

/* ── Chart rendering ─────────────────────────────────── */
function fetchAndRenderChart(ticker, period) {
  fetch(`/api/price-history?ticker=${encodeURIComponent(ticker)}&period=${period}`)
    .then(r => r.json())
    .then(data => {
      if (data.error) return;
      renderCandlestick(data, ticker);
    })
    .catch(() => {});
}

function renderCandlestick(data, ticker) {
  const { dates, open, high, low, close, volume } = data;
  if (!dates || !close || close.length === 0) {
    $('priceChart').innerHTML = '<p style="color:var(--text-muted);padding:2rem;text-align:center">Chart data unavailable</p>';
    return;
  }

  const candleTrace = {
    type: 'candlestick',
    x: dates, open, high, low, close,
    name: ticker,
    increasing: { line: { color: '#3fb950' }, fillcolor: 'rgba(63,185,80,.3)' },
    decreasing: { line: { color: '#f85149' }, fillcolor: 'rgba(248,81,73,.3)' },
  };

  const volTrace = {
    type: 'bar',
    x: dates, y: volume,
    name: 'Volume',
    yaxis: 'y2',
    marker: {
      color: close.map((c, i) => i === 0 ? '#3fb950' : c >= (close[i - 1] || c) ? 'rgba(63,185,80,.4)' : 'rgba(248,81,73,.4)')
    },
    showlegend: false,
  };

  const layout = {
    paper_bgcolor: 'transparent',
    plot_bgcolor:  'transparent',
    font: { color: '#8b949e', family: 'Inter, sans-serif', size: 11 },
    margin: { l: 50, r: 20, t: 10, b: 40 },
    xaxis: {
      gridcolor: '#21262d', showgrid: true, rangeslider: { visible: false },
      type: 'category', tickfont: { size: 10 },
    },
    yaxis: {
      gridcolor: '#21262d', showgrid: true, side: 'left',
      domain: [0.25, 1],
    },
    yaxis2: {
      gridcolor: 'transparent', showgrid: false, side: 'right',
      domain: [0, 0.2], title: { text: 'Volume', font: { size: 10 } },
    },
    showlegend: false,
  };

  Plotly.newPlot('priceChart', [candleTrace, volTrace], layout, {
    responsive: true,
    displayModeBar: false,
  });
}

/* ── Helpers ─────────────────────────────────────────── */
function setSection(name) {
  $('progressSection').classList.toggle('hidden', name !== 'progress');
  $('errorSection').classList.toggle('hidden', name !== 'error');
  $('resultsSection').classList.toggle('hidden', name !== 'results');
}

function resetUI() {
  setSection('none');
  $('analyzeBtn').disabled = false;
}

function showError(msg) {
  $('analyzeBtn').disabled = false;
  $('errorMessage').textContent = msg || 'An unexpected error occurred.';
  setSection('error');
}

function addLog(type, msg) {
  const log = $('progressLog');
  const row = document.createElement('div');
  row.className = 'log-entry';
  row.innerHTML = `<span class="log-icon ${type === 'tool' ? 'tool' : ''}">${type === 'tool' ? '⚙' : '›'}</span><span>${escHtml(msg)}</span>`;
  log.appendChild(row);
  log.scrollTop = log.scrollHeight;
}

function switchTab(tabName) {
  $$('.tab-btn').forEach(b => b.classList.toggle('active', b.dataset.tab === tabName));
  $$('.tab-content').forEach(c => c.classList.toggle('active', c.id === `tab-${tabName}`));
}

function applyRating(el, rating) {
  if (!el) return;
  const r = (rating || '—').trim().toUpperCase();
  el.textContent = r;
  // Build class from rating: "STRONG BUY" -> "rating-STRONG_BUY"
  el.className = 'rating-badge rating-' + r.replace(/\s+/g, '_');
}

function ratingClass(r) {
  const s = (r || '').toUpperCase();
  if (s === 'STRONG BUY' || s === 'STRONG_BUY') return 'strong-buy';
  if (s === 'BUY') return 'buy';
  if (s === 'SELL') return 'sell';
  if (s === 'STRONG SELL' || s === 'STRONG_SELL') return 'strong-sell';
  return 'neutral';
}

function setText(id, val) {
  const el = $(id);
  if (el) el.textContent = val || '—';
}

function makeCard(label, value, sub) {
  const el = document.createElement('div');
  el.className = 'metric-card';
  el.innerHTML = `
    <div class="mc-label">${escHtml(label)}</div>
    <div class="mc-value">${escHtml(String(value))}</div>
    ${sub ? `<div class="mc-sub">${escHtml(sub)}</div>` : ''}
  `;
  return el;
}

function renderList(container, items, type) {
  if (!container || !Array.isArray(items)) return;
  container.innerHTML = '';
  items.forEach(item => {
    const el = document.createElement('div');
    el.className = `${type}-item`;
    el.textContent = item;
    container.appendChild(el);
  });
}

function buildNewsItem(article) {
  const el = document.createElement('div');
  el.className = 'news-item';
  const title = article.url
    ? `<a href="${escHtml(article.url)}" target="_blank" rel="noopener">${escHtml(article.title)}</a>`
    : escHtml(article.title);
  el.innerHTML = `
    <div class="news-source-date">
      <span class="news-source">${escHtml(article.source || 'Unknown')}</span>
      <span class="news-date">${escHtml(article.date || '')}</span>
    </div>
    <div class="news-title">${title}</div>
    ${article.summary ? `<div class="news-summary">${escHtml(article.summary.slice(0, 180))}</div>` : ''}
  `;
  return el;
}

function fmtNum(n) {
  const num = parseFloat(n);
  if (isNaN(num)) return n;
  return num.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function escHtml(str) {
  if (str == null) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}
