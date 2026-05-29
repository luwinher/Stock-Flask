const centerColumns = {
  industry_flow: ['industry', 'amount', 'yesterday_amount', 'growth_rate', 'avg_growth_5d', 'stock_count'],
  industry_ma_drop: ['stock_code', 'stock_name', 'industry', 'current_price', 'ma5', 'ma20', 'ma60', 'below_count', 'risk_level', 'macd_cross_label'],
  building_alert: ['stock_code', 'stock_name', 'industry', 'current_price', 'total_score', 'level_label', 'trend_channel', 'reasons'],
  industry_top5_building: ['industry_rank', 'stock_code', 'stock_name', 'industry', 'industry_amount', 'industry_growth_rate', 'total_score', 'level_label'],
  uptrend_exit: ['stock_code', 'stock_name', 'close_price', 'ma5', 'ma10', 'ma20', 'channel', 'score', 'action', 'deductions']
};

const labelMap = {
  stock_code: '代码',
  stock_name: '名称',
  industry: '行业',
  amount: '成交额',
  yesterday_amount: '昨日成交',
  growth_rate: '增长率%',
  avg_growth_5d: '5日均增长%',
  stock_count: '股票数',
  current_price: '现价',
  close_price: '收盘价',
  ma5: 'MA5',
  ma10: 'MA10',
  ma20: 'MA20',
  ma60: 'MA60',
  below_count: '跌破数',
  risk_level: '风险',
  macd_cross_label: 'MACD',
  total_score: '总分',
  level_label: '等级',
  trend_channel: '通道',
  reasons: '理由',
  industry_rank: '行业排名',
  industry_amount: '行业成交额',
  industry_growth_rate: '行业增长%',
  channel: '通道',
  score: '风控分',
  action: '动作',
  deductions: '扣分'
};

function pretty(value) {
  if (value === null || value === undefined || value === '') return '--';
  if (typeof value === 'boolean') return value ? '是' : '否';
  return value;
}

async function postJson(url, body = {}) {
  const response = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body)
  });
  const payload = await response.json();
  if (!response.ok && !payload.message) {
    payload.message = `HTTP ${response.status}`;
  }
  return payload;
}

document.querySelectorAll('[data-trigger]').forEach((button) => {
  button.addEventListener('click', async () => {
    const reportType = button.dataset.trigger;
    if (!window.confirm(`确认生成 ${button.textContent.trim()} 报表？`)) return;
    button.disabled = true;
    const output = document.querySelector('#trigger-output');
    output.hidden = false;
    output.textContent = '运行中...';
    const result = await postJson(`/api/trigger/${reportType}`);
    output.textContent = JSON.stringify(result, null, 2);
    button.disabled = false;
    if (result.success) window.setTimeout(() => window.location.reload(), 800);
  });
});

document.querySelectorAll('[data-center-trigger]').forEach((button) => {
  button.addEventListener('click', async () => {
    const center = button.dataset.centerTrigger;
    if (!window.confirm(`确认批量生成 ${button.textContent.trim()}？`)) return;
    button.disabled = true;
    const output = document.querySelector('#trigger-output');
    output.hidden = false;
    output.textContent = '批量运行中...';
    const result = await postJson(`/api/center-trigger/${center}`);
    output.textContent = JSON.stringify(result, null, 2);
    button.disabled = false;
    window.setTimeout(() => window.location.reload(), 1200);
  });
});

if (window.Stock168Center) {
  const module = window.Stock168Center.module;
  let page = 1;
  let pages = 1;

  const params = () => {
    const query = new URLSearchParams();
    const date = document.querySelector('#filter-date').value;
    const keyword = document.querySelector('#filter-keyword').value.trim();
    const industry = document.querySelector('#filter-industry').value.trim();
    const level = document.querySelector('#filter-level').value.trim();
    const score = document.querySelector('#filter-score').value.trim();
    if (date) query.set('date', date);
    if (keyword) query.set('keyword', keyword);
    if (industry) query.set('industry', industry);
    if (level) query.set('level', level);
    if (score) query.set('score_min', score);
    query.set('page', page);
    query.set('page_size', 20);
    return query;
  };

  async function loadDates() {
    try {
      const response = await fetch(`/api/${module}/dates`);
      const payload = await response.json();
      if (!payload.success) return;
      const select = document.querySelector('#filter-date');
      payload.data.forEach((date) => {
        const option = document.createElement('option');
        option.value = date;
        option.textContent = date;
        select.appendChild(option);
      });
    } catch (_) {}
  }

  async function loadData() {
    const response = await fetch(`/api/${module}/data?${params().toString()}`);
    const payload = await response.json();
    const body = document.querySelector('#center-body');
    const head = document.querySelector('#center-head');
    const summary = document.querySelector('#summary-grid');
    if (!payload.success) {
      body.innerHTML = `<tr><td class="empty">${payload.message || '加载失败'}</td></tr>`;
      return;
    }
    const data = payload.data;
    const rows = data.stocks || [];
    const columns = centerColumns[module] || Object.keys(rows[0] || {});
    head.innerHTML = columns.map((column) => `<th>${labelMap[column] || column}</th>`).join('');
    body.innerHTML = rows.length
      ? rows.map((row) => `<tr>${columns.map((column) => `<td>${pretty(row[column])}</td>`).join('')}</tr>`).join('')
      : `<tr><td class="empty" colspan="${columns.length || 1}">暂无数据</td></tr>`;
    summary.innerHTML = Object.entries(data.summary || {})
      .filter(([, value]) => typeof value !== 'object')
      .slice(0, 8)
      .map(([key, value]) => `<div class="metric"><span>${key}</span><strong>${pretty(value)}</strong></div>`)
      .join('');
    pages = data.pagination.pages || 1;
    document.querySelector('#page-info').textContent = `第 ${data.pagination.page} / ${pages} 页，共 ${data.pagination.total} 条`;
    document.querySelector('#export-center').href = `/api/${module}/export/csv?${params().toString()}`;
  }

  document.querySelector('#refresh-center').addEventListener('click', () => { page = 1; loadData(); });
  document.querySelector('#prev-page').addEventListener('click', () => { if (page > 1) { page -= 1; loadData(); } });
  document.querySelector('#next-page').addEventListener('click', () => { if (page < pages) { page += 1; loadData(); } });
  document.querySelectorAll('.filters input, .filters select').forEach((input) => {
    input.addEventListener('change', () => { page = 1; loadData(); });
    input.addEventListener('keydown', (event) => { if (event.key === 'Enter') { page = 1; loadData(); } });
  });
  loadDates().then(loadData);
}

if (window.Stock168Admin) {
  const output = document.querySelector('#admin-output');
  const taskBody = document.querySelector('#task-body');
  const logBody = document.querySelector('#log-body');

  async function loadTasks() {
    const response = await fetch('/scheduler/tasks');
    const payload = await response.json();
    const tasks = payload.data?.tasks || [];
    taskBody.innerHTML = tasks.length ? tasks.map((task) => `
      <tr>
        <td>${task.id}</td>
        <td>${task.name}</td>
        <td>${task.report_type}</td>
        <td>${task.frequency_type}</td>
        <td>${task.enabled ? '是' : '否'}</td>
        <td>${pretty(task.last_run_status)}</td>
        <td>
          <button class="button small ghost" data-task-run="${task.id}">立即执行</button>
          <button class="button small ghost" data-task-toggle="${task.id}">${task.enabled ? '禁用' : '启用'}</button>
        </td>
      </tr>`).join('') : '<tr><td class="empty" colspan="7">暂无任务</td></tr>';
  }

  async function loadLogs() {
    const response = await fetch('/scheduler/logs?limit=20');
    const payload = await response.json();
    const logs = payload.data || [];
    logBody.innerHTML = logs.length ? logs.map((log) => `
      <tr>
        <td>${log.id}</td>
        <td>${log.report_type}</td>
        <td>${log.status}</td>
        <td>${pretty(log.started_at)}</td>
        <td>${pretty(log.duration)}</td>
        <td>${pretty(log.message)}</td>
      </tr>`).join('') : '<tr><td class="empty" colspan="6">暂无日志</td></tr>';
  }

  document.querySelector('#task-form').addEventListener('submit', async (event) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const body = Object.fromEntries(form.entries());
    body.enabled = form.get('enabled') === 'on';
    ['hour_at', 'minute_at', 'minute_interval'].forEach((key) => {
      body[key] = body[key] === '' ? null : Number(body[key]);
    });
    output.hidden = false;
    output.textContent = JSON.stringify(await postJson('/scheduler/tasks', body), null, 2);
    await loadTasks();
  });

  document.addEventListener('click', async (event) => {
    const runId = event.target.dataset?.taskRun;
    const toggleId = event.target.dataset?.taskToggle;
    if (runId) {
      output.hidden = false;
      output.textContent = '任务运行中...';
      output.textContent = JSON.stringify(await postJson(`/scheduler/tasks/${runId}/run`), null, 2);
      await loadTasks();
      await loadLogs();
    }
    if (toggleId) {
      output.hidden = false;
      output.textContent = JSON.stringify(await postJson(`/scheduler/tasks/${toggleId}/toggle`), null, 2);
      await loadTasks();
    }
  });

  document.querySelector('#reload-tasks').addEventListener('click', loadTasks);
  document.querySelector('#reload-logs').addEventListener('click', loadLogs);
  loadTasks();
  loadLogs();
}
