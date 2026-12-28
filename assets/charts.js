/* The two charts of the dashboard, drawn as SVG without any library.
 * Colors come from CSS classes, so changing the theme needs no redraw. */
(function () {
  'use strict';
  const { h, jobOf, isUndone, JOBS, MONTHS, monthLabel, courtShort, br, plural } = Core;

  // ---------- shared tooltip (text only, never HTML) ----------
  const tip = document.createElement('div');
  tip.id = 'tip';
  tip.setAttribute('aria-hidden', 'true'); // everything it says is also in labels or tables
  document.body.appendChild(tip);
  const Tip = {
    show(x, y, lines) {
      tip.replaceChildren(...lines.filter(Boolean).map((line, i) => {
        const el = document.createElement(i ? 'span' : 'strong');
        el.textContent = line;
        return el;
      }));
      tip.classList.add('on');
      const box = tip.getBoundingClientRect(), gap = 14;
      tip.style.left = Math.max(8, Math.min(x + gap, innerWidth - box.width - 8)) + 'px';
      tip.style.top = (y - box.height - gap < 8 ? y + gap : y - box.height - gap) + 'px';
    },
    hide() { tip.classList.remove('on'); },
  };
  addEventListener('scroll', Tip.hide, { passive: true });

  const monthSummary = m => [
    m.analista && `${m.analista} de Analista`,
    m.tecnico && `${m.tecnico} de Técnico`,
    m.undone && `${m.undone} depois sem efeito`,
  ].filter(Boolean).join(', ');

  // ---------- one dot per person ----------
  // Fewest dots per row that still fits the height: columns stay tall enough to
  // be compared, on a phone and on a wide screen.
  function dotLayout(width, months, tallest, maxHeight) {
    const column = width / months, usable = column - Math.max(3, column * 0.16);
    for (let perRow = 1; ; perRow++) {
      const pitch = Math.min(13, usable / perRow);
      const height = Math.ceil(tallest / perRow) * pitch;
      if (height <= maxHeight || pitch < 5) return { column, perRow, pitch, height };
    }
  }

  // Bottom to top: Analista, Técnico; inside each, the undone ones come last.
  const dotOrder = r => (jobOf(r) === 'analista' ? 0 : 2) + (isUndone(r) ? 1 : 0);

  function dots(el, series, { maxHeight = 220, href }) {
    const width = el.clientWidth;
    if (!width || !series.length) { el.replaceChildren(); return; }
    const tallest = Math.max(1, ...series.map(m => m.total));
    const { column, perRow, pitch, height } = dotLayout(width, series.length, tallest, maxHeight);
    const top = 20, base = top + height, radius = pitch / 2 - Math.min(1, pitch * 0.12);
    const wide = column >= 34;
    const last = series.length - 1, peak = series.findIndex(m => m.total === tallest);
    const placed = series.map((m, i) => m.records.slice()
      .sort((a, b) => dotOrder(a) - dotOrder(b) || a.data.localeCompare(b.data))
      .map((r, k) => ({
        r,
        x: i * column + (column - perRow * pitch) / 2 + (k % perRow + 0.5) * pitch,
        y: base - (Math.floor(k / perRow) + 0.5) * pitch,
      })));

    const svg = h`<svg width="${width}" height="${base + 40}" viewBox="0 0 ${width} ${base + 40}" role="group"
        aria-label="Convocações por mês, um ponto por pessoa">
      <line class="axis" x1="0" x2="${width}" y1="${base + 3}" y2="${base + 3}"/>
      ${series.map((m, i) => {
        const mid = i * column + column / 2, [year, month] = m.month.split('-');
        const tick = wide || (+month - 1) % 3 === 0;
        const cap = wide || i === peak || i === last;
        const capY = base - Math.ceil(m.total / perRow) * pitch - 6;
        return h`<a class="month" href="${href(m)}" data-i="${i}"
            aria-label="${monthLabel(m.month)}: ${plural(m.total, 'convocação', 'convocações')}${m.total ? ` (${monthSummary(m)})` : ''}">
          <rect class="hit" x="${i * column}" y="0" width="${column}" height="${base + 40}"/>
          ${placed[i].map(d => h`<circle class="${jobOf(d.r)}${isUndone(d.r) ? ' undone' : ''}"
              cx="${d.x.toFixed(1)}" cy="${d.y.toFixed(1)}" r="${(isUndone(d.r) ? radius - 0.6 : radius).toFixed(2)}"/>`)}
          ${cap && h`<text class="cap" x="${mid}" y="${capY}">${m.total}</text>`}
          ${tick && h`<text class="tick" x="${mid}" y="${base + 20}">${MONTHS[+month - 1]}</text>`}
          ${(i === 0 || month === '01') && h`<text class="tick year" x="${Math.max(mid, 15)}" y="${base + 35}">${year}</text>`}
        </a>`;
      })}
    </svg>`;
    el.innerHTML = svg;

    el.onpointermove = e => {
      const a = e.target.closest('.month');
      if (!a) return Tip.hide();
      const i = +a.dataset.i, m = series[i], box = el.getBoundingClientRect();
      const x = e.clientX - box.left, y = e.clientY - box.top;
      const near = placed[i].map(d => ({ d, far: Math.hypot(d.x - x, d.y - y) })).sort((p, q) => p.far - q.far)[0];
      if (near && near.far <= pitch) {
        const r = near.d.r;
        return Tip.show(e.clientX, e.clientY, [r.nome,
          `${JOBS[jobOf(r)]}, ${courtShort(r.uf)}${r.classificacao ? `, ${r.classificacao}º lugar` : ''}`,
          `Convocação de ${br(r.data)}`,
          isUndone(r) && `Sem efeito em ${br(r.sem_efeito_em)}${r.sem_efeito_motivo ? `: ${r.sem_efeito_motivo.toLowerCase()}` : ''}`]);
      }
      Tip.show(e.clientX, e.clientY, [plural(m.total, 'convocação', 'convocações'), monthLabel(m.month), monthSummary(m)]);
    };
    el.onpointerleave = Tip.hide;
  }

  // ---------- running total, on a real time axis ----------
  function niceMax(v) {
    const step = [5, 10, 20, 25, 50, 100, 200, 250, 500, 1000].find(s => v / s <= 5) || 2000;
    return { max: Math.ceil(v / step) * step, step };
  }

  function lines(el, series, { today }) {
    const width = el.clientWidth;
    const all = series.flatMap(s => s.points);
    if (!width || !all.length) { el.replaceChildren(); return; }
    const height = 260, left = 34, right = 96, top = 12, bottom = height - 28;
    const start = all.map(p => p.date).sort()[0];
    const span = Math.max(1, Core.daysBetween(start, today));
    const { max, step } = niceMax(Math.max(...all.map(p => p.value)));
    const X = date => left + Core.daysBetween(start, date) / span * (width - left - right);
    const Y = value => bottom - value / max * (bottom - top);
    const valueAt = (s, date) => s.points.reduce((v, p) => p.date <= date ? p.value : v, 0);

    const months = [];
    for (let [y, m] = start.split('-').map(Number); ;) {
      m === 12 ? (y++, m = 1) : m++;
      const first = `${y}-${String(m).padStart(2, '0')}-01`;
      if (first > today) break;
      months.push(first);
    }
    const every = Math.max(1, Math.ceil(months.length / ((width - left - right) / 64)));

    // Steps, not slopes: the total only changes on the day an act is published.
    const path = s => s.points.reduce((d, p) => `${d}H${X(p.date).toFixed(1)}V${Y(p.value).toFixed(1)}`,
      `M${X(start).toFixed(1)} ${Y(0)}`) + `H${X(today).toFixed(1)}`;
    const ends = series.map(s => ({ s, value: valueAt(s, today) })).map(e => ({ ...e, y: Y(e.value) }))
      .sort((a, b) => a.y - b.y);
    ends.forEach((e, i) => { if (i && e.y - ends[i - 1].y < 34) e.y = ends[i - 1].y + 34; });

    el.innerHTML = h`<svg width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" tabindex="0" role="img"
        aria-label="Total acumulado de convocações publicadas: ${ends.map(e => `${e.s.name} ${e.value}`).join(', ')}. Use as setas para percorrer as datas.">
      ${Array.from({ length: max / step + 1 }, (_, i) => i * step).map(v => h`
        <line class="${v ? 'grid' : 'axis'}" x1="${left}" x2="${width - right}" y1="${Y(v)}" y2="${Y(v)}"/>
        <text class="tick end" x="${left - 8}" y="${Y(v) + 4}">${v}</text>`)}
      ${months.filter((_, i) => i % every === 0).map(d => h`
        <text class="tick" x="${X(d)}" y="${bottom + 20}">${MONTHS[+d.slice(5, 7) - 1]}/${d.slice(2, 4)}</text>`)}
      ${series.map(s => h`<path class="line ${s.id}" d="${path(s)}"/>`)}
      <line class="cross" y1="${top}" y2="${bottom}"/>
      ${ends.map(e => h`<circle class="${e.s.id} ring" cx="${X(today)}" cy="${Y(e.value)}" r="4.5"/>
        <text class="endlabel" x="${X(today) + 12}" y="${e.y + 1}"><tspan class="endvalue">${e.value}</tspan>
        <tspan x="${X(today) + 12}" dy="15">${e.s.name}</tspan></text>`)}
    </svg>`;

    const svg = el.firstElementChild, cross = svg.querySelector('.cross');
    const dates = [...new Set(all.map(p => p.date))].sort();
    let at = dates.length - 1;
    const show = date => {
      const x = X(date), box = svg.getBoundingClientRect();
      cross.setAttribute('x1', x); cross.setAttribute('x2', x);
      cross.classList.add('on');
      Tip.show(box.left + x, box.top + top + 60, [br(date), ...series.map(s => `${valueAt(s, date)} de ${s.name}`)]);
    };
    const hide = () => { cross.classList.remove('on'); Tip.hide(); };
    svg.onpointermove = e => {
      const x = e.clientX - svg.getBoundingClientRect().left;
      at = dates.reduce((best, d, i) => Math.abs(X(d) - x) < Math.abs(X(dates[best]) - x) ? i : best, 0);
      show(dates[at]);
    };
    svg.onpointerleave = hide;
    svg.onblur = hide;
    svg.onkeydown = e => {
      const move = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
      if (!move) return;
      e.preventDefault();
      at = Math.min(dates.length - 1, Math.max(0, at + move));
      show(dates[at]);
    };
  }

  window.Charts = { dots, lines, hideTip: Tip.hide };
})();
