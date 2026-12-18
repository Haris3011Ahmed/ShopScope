/* ShopScope charts: small dependency-free SVG charts.
 *
 * Markup: <div class="chart" data-chart='{"type":"line", ...}'></div>
 * Types:
 *   line     {labels:[], series:[{name, values:[], area?:bool, dashed?:bool}], money?:bool, unit?:str}
 *   bar      {labels:[], series:[{name, values:[]}], money?:bool}            vertical bars (1-2 series)
 *   hbar     {labels:[], values:[], money?:bool, note?:[]}                    ranked horizontal bars
 *   heatmap  {rows:[], cols:[], values:[[...]], money?:bool}                  sequential blue
 * Every chart gets a hover tooltip and a "Show as table" view built from the same data.
 * Colours follow the validated categorical order (blue, orange, aqua, yellow...) with
 * separate light and dark steps; text always uses the page's text colours.
 */
(() => {
  const SVGNS = 'http://www.w3.org/2000/svg';
  const PALETTE = {
    light: ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17', '#6a4ce2', '#ec4647'],
    dark: ['#338ced', '#e76624', '#00a888', '#d28e05', '#e24d8b', '#0aac23', '#9887ef', '#eb6263'],
  };
  const RAMP = ['#e8f1fd', '#cce3fd', '#9dc8f7', '#6aabf1', '#338ced', '#2370cd', '#1757ac', '#0e3d7e'];
  const RAMP_DARK = ['#1d2430', '#17325a', '#0f4a96', '#1757ac', '#2370cd', '#338ced', '#6aabf1', '#b6d5f8'];
  const currency = () => document.body.dataset.currency || '';
  const mode = () => (document.documentElement.dataset.mode === 'dark' ? 'dark' : 'light');
  const colour = (i) => PALETTE[mode()][i % 8];

  function fmt(value, money, unit) {
    if (value === null || value === undefined || Number.isNaN(value)) return '—';
    const abs = Math.abs(value);
    const digits = money ? 2 : (Number.isInteger(value) ? 0 : 1);
    const text = Number(value).toLocaleString(undefined, { minimumFractionDigits: digits, maximumFractionDigits: digits });
    if (money) return `${currency()} ${text}`.trim();
    return unit ? `${text} ${unit}` : text;
  }
  function short(value, money) {
    const abs = Math.abs(value);
    let text;
    if (abs >= 1e6) text = (value / 1e6).toFixed(abs >= 1e7 ? 0 : 1) + 'M';
    else if (abs >= 1e3) text = (value / 1e3).toFixed(abs >= 1e4 ? 0 : 1) + 'k';
    else text = String(Math.round(value * 100) / 100);
    return text;
  }
  // "2026-12-18" -> "18 Dec" for axis labels; anything else is left alone.
  const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  function axisLabel(cfg, i) {
    if (cfg.short_labels) return cfg.short_labels[i];
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(cfg.labels[i]);
    return m ? `${Number(m[3])} ${MONTHS[Number(m[2]) - 1]}` : cfg.labels[i];
  }
  function niceTicks(min, max, count = 4) {
    if (min === max) { max = min + 1; }
    const span = max - min;
    const raw = span / count;
    const power = Math.pow(10, Math.floor(Math.log10(raw)));
    const step = [1, 2, 2.5, 5, 10].map((m) => m * power).find((s) => s >= raw) || power * 10;
    const start = Math.floor(min / step) * step;
    const ticks = [];
    for (let v = start; v <= max + step * 0.5; v += step) ticks.push(Math.round(v * 1e6) / 1e6);
    return ticks;
  }
  function el(name, attrs = {}, parent) {
    const node = document.createElementNS(SVGNS, name);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    if (parent) parent.appendChild(node);
    return node;
  }
  function tooltip(host) {
    let tip = host.querySelector('.chart-tip');
    if (!tip) {
      tip = document.createElement('div');
      tip.className = 'chart-tip';
      tip.hidden = true;
      host.appendChild(tip);
    }
    return {
      show(x, y, html) {
        tip.innerHTML = html;
        tip.hidden = false;
        const w = tip.offsetWidth, hostW = host.clientWidth;
        tip.style.left = Math.max(4, Math.min(hostW - w - 4, x - w / 2)) + 'px';
        tip.style.top = Math.max(0, y - tip.offsetHeight - 10) + 'px';
      },
      hide() { tip.hidden = true; },
    };
  }
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

  function legend(host, names, colours = []) {
    if (names.length < 2) return;
    const box = document.createElement('div');
    box.className = 'chart-legend';
    names.forEach((n, i) => {
      const item = document.createElement('span');
      item.innerHTML = `<i style="background:${colour(colours[i] ?? i)}"></i>${esc(n)}`;
      box.appendChild(item);
    });
    host.appendChild(box);
  }

  function tableView(host, head, rows) {
    const details = document.createElement('details');
    details.className = 'chart-table';
    details.innerHTML = `<summary>Show as table</summary><div class="table-wrap"><table class="t"><thead><tr>${head.map((h) => `<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${rows.map((r) => `<tr>${r.map((c, i) => `<td${i ? ' class="tabular"' : ''}>${esc(c)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
    host.appendChild(details);
  }

  // ---------------------------------------------------------------- line
  function line(host, cfg) {
    const W = host.clientWidth || 600, H = cfg.height || 240;
    const pad = { l: 52, r: 14, t: 12, b: 28 };
    const series = cfg.series.filter((s) => s.values && s.values.length);
    const n = cfg.labels.length;
    if (!n) return empty(host);
    const all = series.flatMap((s) => s.values.filter((v) => v !== null));
    const ticks = niceTicks(Math.min(0, ...all), Math.max(...all, 0));
    const lo = ticks[0], hi = ticks[ticks.length - 1];
    const x = (i) => pad.l + (n === 1 ? (W - pad.l - pad.r) / 2 : (i * (W - pad.l - pad.r)) / (n - 1));
    const y = (v) => pad.t + (H - pad.t - pad.b) * (1 - (v - lo) / (hi - lo || 1));
    const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: 'img', 'aria-label': cfg.label || 'Chart' });
    ticks.forEach((t) => {
      el('line', { x1: pad.l, x2: W - pad.r, y1: y(t), y2: y(t), class: t === 0 ? 'chart-zero' : 'chart-grid' }, svg);
      const label = el('text', { x: pad.l - 8, y: y(t) + 4, 'text-anchor': 'end', class: 'chart-axis' }, svg);
      label.textContent = short(t, cfg.money);
    });
    const every = Math.max(1, Math.ceil(n / Math.max(2, Math.floor((W - pad.l) / 70))));
    cfg.labels.forEach((lab, i) => {
      if (i % every && i !== n - 1) return;
      if (i !== n - 1 && n - 1 - i < every) return;
      const t = el('text', { x: x(i), y: H - 8, 'text-anchor': i === 0 ? 'start' : (i === n - 1 ? 'end' : 'middle'), class: 'chart-axis' }, svg);
      t.textContent = axisLabel(cfg, i);
    });
    series.forEach((s, si) => {
      const c = s.colour !== undefined ? colour(s.colour) : colour(si);
      const pts = s.values.map((v, i) => (v === null ? null : [x(i), y(v)]));
      let d = '', started = false;
      pts.forEach((p) => { if (!p) { started = false; return; } d += (started ? 'L' : 'M') + p[0].toFixed(1) + ',' + p[1].toFixed(1); started = true; });
      if (s.area) {
        const valid = pts.filter(Boolean);
        if (valid.length) {
          const area = d + `L${valid[valid.length - 1][0].toFixed(1)},${y(Math.max(lo, 0))}L${valid[0][0].toFixed(1)},${y(Math.max(lo, 0))}Z`;
          el('path', { d: area, fill: c, opacity: 0.12 }, svg);
        }
      }
      el('path', { d, fill: 'none', stroke: c, 'stroke-width': 2, 'stroke-linejoin': 'round', 'stroke-linecap': 'round', 'stroke-dasharray': s.dashed ? '5 4' : '' }, svg);
      if (n <= 40) pts.forEach((p) => p && el('circle', { cx: p[0], cy: p[1], r: 2.5, fill: c }, svg));
    });
    const cross = el('line', { y1: pad.t, y2: H - pad.b, class: 'chart-cross', visibility: 'hidden' }, svg);
    const dots = series.map((s, si) => el('circle', { r: 4.5, fill: s.colour !== undefined ? colour(s.colour) : colour(si), stroke: 'var(--surface-1)', 'stroke-width': 2, visibility: 'hidden' }, svg));
    const hit = el('rect', { x: pad.l, y: pad.t, width: W - pad.l - pad.r, height: H - pad.t - pad.b, fill: 'transparent' }, svg);
    const tip = tooltip(host);
    hit.addEventListener('mousemove', (e) => {
      const box = svg.getBoundingClientRect();
      const px = ((e.clientX - box.left) / box.width) * W;
      const i = Math.max(0, Math.min(n - 1, Math.round(((px - pad.l) / (W - pad.l - pad.r)) * (n - 1))));
      cross.setAttribute('x1', x(i)); cross.setAttribute('x2', x(i)); cross.setAttribute('visibility', 'visible');
      let html = `<b>${esc(cfg.labels[i])}</b>`;
      series.forEach((s, si) => {
        const v = s.values[i];
        dots[si].setAttribute('visibility', v === null ? 'hidden' : 'visible');
        if (v !== null) { dots[si].setAttribute('cx', x(i)); dots[si].setAttribute('cy', y(v)); }
        html += `<span><i style="background:${s.colour !== undefined ? colour(s.colour) : colour(si)}"></i>${esc(s.name)}: ${esc(fmt(v, cfg.money, cfg.unit))}</span>`;
      });
      tip.show((x(i) / W) * box.width, (Math.min(...series.map((s) => (s.values[i] === null ? H : y(s.values[i])))) / H) * box.height, html);
    });
    hit.addEventListener('mouseleave', () => { tip.hide(); cross.setAttribute('visibility', 'hidden'); dots.forEach((d) => d.setAttribute('visibility', 'hidden')); });
    host.appendChild(svg);
    legend(host, series.map((s) => s.name), series.map((s) => s.colour));
    tableView(host, [cfg.x_name || 'Date', ...series.map((s) => s.name)], cfg.labels.map((lab, i) => [lab, ...series.map((s) => fmt(s.values[i], cfg.money, cfg.unit))]));
  }

  // ----------------------------------------------------------------- bar
  function bar(host, cfg) {
    const W = host.clientWidth || 600, H = cfg.height || 220;
    const pad = { l: 52, r: 10, t: 12, b: 28 };
    const series = cfg.series;
    const n = cfg.labels.length;
    if (!n) return empty(host);
    const all = series.flatMap((s) => s.values);
    const ticks = niceTicks(Math.min(0, ...all), Math.max(...all, 0));
    const lo = ticks[0], hi = ticks[ticks.length - 1];
    const y = (v) => pad.t + (H - pad.t - pad.b) * (1 - (v - lo) / (hi - lo || 1));
    const slot = (W - pad.l - pad.r) / n;
    const gap = 2;
    const bw = Math.max(2, Math.min(36, (slot - 6) / series.length - gap));
    const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: 'img', 'aria-label': cfg.label || 'Chart' });
    ticks.forEach((t) => {
      el('line', { x1: pad.l, x2: W - pad.r, y1: y(t), y2: y(t), class: t === 0 ? 'chart-zero' : 'chart-grid' }, svg);
      const label = el('text', { x: pad.l - 8, y: y(t) + 4, 'text-anchor': 'end', class: 'chart-axis' }, svg);
      label.textContent = short(t, cfg.money);
    });
    const every = Math.max(1, Math.ceil(n / Math.max(2, Math.floor((W - pad.l) / 56))));
    const tip = tooltip(host);
    cfg.labels.forEach((lab, i) => {
      const cx = pad.l + slot * i + slot / 2;
      if (i % every === 0) {
        const t = el('text', { x: cx, y: H - 8, 'text-anchor': 'middle', class: 'chart-axis' }, svg);
        t.textContent = axisLabel(cfg, i);
      }
      const groupW = series.length * (bw + gap) - gap;
      series.forEach((s, si) => {
        const v = s.values[i] || 0;
        const top = y(Math.max(v, 0)), base = y(Math.min(v, 0));
        const h = Math.max(v ? 1 : 0, base - top);
        const bx = cx - groupW / 2 + si * (bw + gap);
        const r = Math.min(4, bw / 2, h);
        // rounded data end, square at the baseline
        const path = v >= 0
          ? `M${bx},${top + h}V${top + r}Q${bx},${top} ${bx + r},${top}H${bx + bw - r}Q${bx + bw},${top} ${bx + bw},${top + r}V${top + h}Z`
          : `M${bx},${top}V${top + h - r}Q${bx},${top + h} ${bx + r},${top + h}H${bx + bw - r}Q${bx + bw},${top + h} ${bx + bw},${top + h - r}V${top}Z`;
        el('path', { d: path, fill: colour(s.colour !== undefined ? s.colour : si) }, svg);
      });
      const hit = el('rect', { x: pad.l + slot * i, y: pad.t, width: slot, height: H - pad.t - pad.b, fill: 'transparent' }, svg);
      hit.addEventListener('mousemove', () => {
        const box = svg.getBoundingClientRect();
        let html = `<b>${esc(lab)}</b>`;
        series.forEach((s, si) => { html += `<span><i style="background:${colour(s.colour !== undefined ? s.colour : si)}"></i>${series.length > 1 || s.name ? esc(s.name) + ': ' : ''}${esc(fmt(s.values[i], cfg.money, cfg.unit))}</span>`; });
        tip.show((cx / W) * box.width, (y(Math.max(...series.map((s) => s.values[i] || 0), 0)) / H) * box.height, html);
        hit.setAttribute('fill', 'var(--chart-hover)');
      });
      hit.addEventListener('mouseleave', () => { tip.hide(); hit.setAttribute('fill', 'transparent'); });
    });
    host.appendChild(svg);
    legend(host, series.map((s) => s.name), series.map((s) => s.colour));
    tableView(host, [cfg.x_name || '', ...series.map((s) => s.name)], cfg.labels.map((lab, i) => [lab, ...series.map((s) => fmt(s.values[i], cfg.money, cfg.unit))]));
  }

  // ---------------------------------------------------------------- hbar
  function hbar(host, cfg) {
    const n = cfg.labels.length;
    if (!n) return empty(host);
    const max = Math.max(...cfg.values.map((v) => Math.abs(v)), 0) || 1;
    const list = document.createElement('div');
    list.className = 'hbar-list';
    list.setAttribute('role', 'img');
    list.setAttribute('aria-label', cfg.label || 'Ranking');
    cfg.labels.forEach((lab, i) => {
      const v = cfg.values[i];
      const row = document.createElement('div');
      row.className = 'hbar-row';
      const share = cfg.total ? ` · ${(v / cfg.total * 100).toFixed(1)}%` : '';
      row.innerHTML = `<span class="hbar-label" title="${esc(lab)}">${esc(lab)}</span><span class="hbar-track">${v > 0 ? `<i style="width:${(v / max * 100).toFixed(1)}%;background:${colour(cfg.colour || 0)}"></i>` : ''}</span><b class="tabular">${esc(fmt(v, cfg.money, cfg.unit))}${share}${cfg.note ? `<small>${esc(cfg.note[i])}</small>` : ''}</b>`;
      list.appendChild(row);
    });
    host.appendChild(list);
    tableView(host, [cfg.x_name || 'Name', cfg.value_name || 'Value'], cfg.labels.map((lab, i) => [lab, fmt(cfg.values[i], cfg.money, cfg.unit)]));
  }

  // ------------------------------------------------------------- heatmap
  function heatmap(host, cfg) {
    const rows = cfg.rows, cols = cfg.cols;
    const max = Math.max(...cfg.values.flat(), 0);
    if (!max) return empty(host);
    const grid = document.createElement('div');
    grid.className = 'heatmap';
    grid.style.gridTemplateColumns = `44px repeat(${cols.length}, minmax(14px, 1fr))`;
    grid.setAttribute('role', 'img');
    grid.setAttribute('aria-label', cfg.label || 'Heatmap');
    const ramp = mode() === 'dark' ? RAMP_DARK : RAMP;
    const tip = tooltip(host);
    grid.appendChild(document.createElement('span'));
    cols.forEach((c, ci) => { const s = document.createElement('span'); s.className = 'heat-col'; s.textContent = ci % 3 === 0 ? c : ''; grid.appendChild(s); });
    rows.forEach((r, ri) => {
      const label = document.createElement('span'); label.className = 'heat-row'; label.textContent = r; grid.appendChild(label);
      cols.forEach((c, ci) => {
        const v = cfg.values[ri][ci] || 0;
        const cell = document.createElement('span');
        cell.className = 'heat-cell';
        const step = v ? Math.min(ramp.length - 1, 1 + Math.floor((v / max) * (ramp.length - 1))) : 0;
        cell.style.background = v ? ramp[step] : 'var(--surface-2)';
        cell.addEventListener('mouseenter', () => {
          const hb = host.getBoundingClientRect(), cb = cell.getBoundingClientRect();
          tip.show(cb.left - hb.left + cb.width / 2, cb.top - hb.top, `<b>${esc(r)} ${esc(c)}</b><span>${esc(fmt(v, cfg.money, cfg.unit))}</span>`);
        });
        cell.addEventListener('mouseleave', () => tip.hide());
        grid.appendChild(cell);
      });
    });
    host.appendChild(grid);
    const scale = document.createElement('div');
    scale.className = 'heat-scale';
    scale.innerHTML = `<span>Less</span>${ramp.slice(1).map((c) => `<i style="background:${c}"></i>`).join('')}<span>More</span>`;
    host.appendChild(scale);
    tableView(host, ['', ...cols], rows.map((r, ri) => [r, ...cols.map((c, ci) => fmt(cfg.values[ri][ci] || 0, cfg.money, cfg.unit))]));
  }

  function empty(host) {
    const p = document.createElement('p');
    p.className = 'muted chart-empty';
    p.textContent = host.dataset.empty || 'No data for this period yet.';
    host.appendChild(p);
  }

  const RENDER = { line, bar, hbar, heatmap };
  function renderAll() {
    document.querySelectorAll('[data-chart]').forEach((host) => {
      let cfg;
      try { cfg = JSON.parse(host.dataset.chart); } catch (_) { return; }
      host.querySelectorAll(':scope > svg, :scope > .chart-legend, :scope > .chart-table, :scope > .hbar-list, :scope > .heatmap, :scope > .heat-scale, :scope > .chart-empty').forEach((n) => n.remove());
      const open = host.dataset.tableOpen === '1';
      (RENDER[cfg.type] || empty)(host, cfg);
      if (open) host.querySelector('.chart-table')?.setAttribute('open', '');
    });
  }
  let width = window.innerWidth;
  window.addEventListener('resize', () => {
    if (Math.abs(window.innerWidth - width) < 40) return;
    width = window.innerWidth;
    clearTimeout(window.__chartTimer);
    window.__chartTimer = setTimeout(renderAll, 150);
  });
  window.addEventListener('shopscope:mode-change', renderAll);
  document.addEventListener('toggle', (e) => {
    const host = e.target.closest && e.target.closest('[data-chart]');
    if (host && e.target.classList.contains('chart-table')) host.dataset.tableOpen = e.target.open ? '1' : '0';
  }, true);
  window.ShopScopeCharts = { render: renderAll };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', renderAll);
  else renderAll();
})();
