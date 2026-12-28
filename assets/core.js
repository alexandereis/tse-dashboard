/* Pure logic of the dashboard: no DOM, no network, no clock.
 * Loaded by the page as window.Core and by the tests through require().
 * Field names of the records (uf, cargo, situacao...) come from
 * data/nomeacoes.json and stay in Portuguese. */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.Core = api;
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  // No prototype: both are looked up with text that comes from the address, and
  // a plain object would answer to "constructor".
  const COURTS = {
    __proto__: null,
    TSE: 'TSE (sede)', AC: 'Acre', AL: 'Alagoas', AP: 'Amapá', AM: 'Amazonas', BA: 'Bahia', CE: 'Ceará',
    DF: 'Distrito Federal', ES: 'Espírito Santo', GO: 'Goiás', MA: 'Maranhão', MT: 'Mato Grosso',
    MS: 'Mato Grosso do Sul', MG: 'Minas Gerais', PA: 'Pará', PB: 'Paraíba', PR: 'Paraná',
    PE: 'Pernambuco', PI: 'Piauí', RJ: 'Rio de Janeiro', RN: 'Rio Grande do Norte',
    RS: 'Rio Grande do Sul', RO: 'Rondônia', RR: 'Roraima', SC: 'Santa Catarina',
    SP: 'São Paulo', SE: 'Sergipe', TO: 'Tocantins',
  };
  const JOBS = { __proto__: null, analista: 'Analista', tecnico: 'Técnico' };
  const VIEWS = ['geral', 'tribunais', 'tribunal', 'lista', 'movimentacoes'];
  const MONTHS = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'];
  const MONTHS_LONG = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto',
    'setembro', 'outubro', 'novembro', 'dezembro'];

  // ---------- text ----------
  const norm = s => (s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  const esc = s => String(s ?? '').replace(/[&<>"']/g,
    c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
  const joinPt = list => list.length < 2 ? (list[0] || '')
    : list.slice(0, -1).join(', ') + ' e ' + list[list.length - 1];
  const courtShort = uf => uf === 'TSE' ? 'TSE' : 'TRE-' + uf;

  // Tagged template that escapes every interpolated value. Text from the
  // official gazette can only reach the page through here, so forgetting to
  // escape is not possible; markup has to be another h`` result.
  class Html { constructor(s) { this.s = s; } toString() { return this.s; } }
  const toHtml = v => v instanceof Html ? v.s
    : Array.isArray(v) ? v.map(toHtml).join('')
    : (v === null || v === undefined || v === false) ? '' : esc(v);
  const h = (strings, ...values) =>
    new Html(strings.reduce((out, s, i) => out + toHtml(values[i - 1]) + s));
  const safeUrl = u => /^https:\/\//i.test(u || '') ? u : '';

  // ---------- dates (ISO yyyy-mm-dd, compared as plain strings) ----------
  const isoInBrasilia = date => new Intl.DateTimeFormat('en-CA',
    { timeZone: 'America/Sao_Paulo', year: 'numeric', month: '2-digit', day: '2-digit' }).format(date);
  const br = iso => iso ? iso.split('-').reverse().join('/') : '';
  const toUtc = iso => { const [y, m, d] = iso.split('-').map(Number); return Date.UTC(y, m - 1, d); };
  const daysBetween = (a, b) => Math.round((toUtc(b) - toUtc(a)) / 864e5);
  const addDays = (iso, n) => new Date(toUtc(iso) + n * 864e5).toISOString().slice(0, 10);
  const addYears = (iso, n) => {
    const [y, m, d] = iso.split('-').map(Number);
    const target = new Date(Date.UTC(y + n, m - 1, d));
    if (target.getUTCMonth() !== m - 1) target.setUTCDate(0); // 29/02 -> 28/02
    return target.toISOString().slice(0, 10);
  };
  const monthLabel = ym => `${MONTHS_LONG[+ym.slice(5) - 1]} de ${ym.slice(0, 4)}`;
  const ago = days => days === 0 ? 'hoje' : days === 1 ? 'ontem' : `há ${days} dias`;

  // ---------- records ----------
  const jobOf = r => /Analista/i.test(r.cargo) ? 'analista' : 'tecnico';
  const isUndone = r => r.situacao === 'sem_efeito';

  // Same key as the collector: a re-nomination (same person and job, another
  // act, after an annulment) is a separate record, so its key carries the act.
  const keyWith = (r, name) => r.uf + '|' + r.cargo + '|' + (name || '').toLowerCase()
    + (r.renomeacao ? '|' + (r.portaria || '') : '');
  const recordKey = r => keyWith(r, r.nome);

  // Records marked "aproveitamento" are listed but never counted (owner's rule).
  function split(records) {
    const published = records.filter(r => !r.aproveitamento);
    return {
      all: records,
      reused: records.filter(r => r.aproveitamento),
      published,
      undone: published.filter(isUndone),
      active: published.filter(r => !isUndone(r)),
    };
  }
  const byJob = (records, job) => job ? records.filter(r => jobOf(r) === job) : records;
  const lastDate = records => records.reduce((max, r) => (r.data || '') > max ? r.data : max, '');

  // Every month from the first nomination to today, INCLUDING the empty ones:
  // skipping a month without nominations hides exactly what the chart is for.
  function monthSeries(published, today) {
    const dates = published.map(r => r.data).filter(Boolean).sort();
    if (!dates.length) return [];
    const last = [dates[dates.length - 1], today || ''].sort().pop().slice(0, 7);
    const out = [];
    let [y, m] = dates[0].split('-').map(Number);
    for (;;) {
      const month = `${y}-${String(m).padStart(2, '0')}`;
      const records = published.filter(r => (r.data || '').slice(0, 7) === month);
      const count = job => records.filter(r => jobOf(r) === job && !isUndone(r)).length;
      out.push({
        month, records, total: records.length,
        analista: count('analista'), tecnico: count('tecnico'),
        undone: records.filter(isUndone).length,
      });
      if (month >= last) return out;
      if (m === 12) { y++; m = 1; } else m++;
    }
  }

  // Published nominations in the last N days against the N days before them.
  function pace(published, today, days = 90) {
    const from = addDays(today, -(days - 1)), before = addDays(from, -days);
    const inRange = (a, b) => published.filter(r => r.data >= a && r.data <= b).length;
    const current = inRange(from, today), previous = inRange(before, addDays(from, -1));
    return { days, current, previous, change: previous ? Math.round((current / previous - 1) * 100) : null };
  }

  function median(numbers) {
    if (!numbers.length) return null;
    const s = numbers.slice().sort((a, b) => a - b), mid = s.length >> 1;
    return s.length % 2 ? s[mid] : Math.round((s[mid - 1] + s[mid]) / 2);
  }

  function undoneStats(parts) {
    const reasons = {};
    parts.undone.forEach(r => { const k = r.sem_efeito_motivo || ''; reasons[k] = (reasons[k] || 0) + 1; });
    const ranked = Object.entries(reasons).map(([reason, n]) => ({ reason, n }))
      .sort((a, b) => (a.reason === '') - (b.reason === '') || b.n - a.n);
    return {
      n: parts.undone.length, total: parts.published.length,
      oneIn: parts.undone.length ? Math.round(parts.published.length / parts.undone.length) : null,
      medianDays: median(parts.undone.filter(r => r.data && r.sem_efeito_em)
        .map(r => daysBetween(r.data, r.sem_efeito_em))),
      reasons: ranked, // "not stated" always comes last
    };
  }

  // Day on which the published nominations went past n.
  function dateOver(published, n) {
    const dates = published.map(r => r.data).filter(Boolean).sort();
    return dates.length > n ? dates[n] : null;
  }

  // Vacancies of the opening notice: 0 = reserve list only, null = not offered.
  function vacancies(contest, job, uf) {
    const tables = (job ? [job] : Object.keys(JOBS)).map(j => contest?.vagas?.[j] || {});
    const sum = list => list.reduce((a, b) => a + b, 0);
    if (!uf) return sum(tables.flatMap(t => Object.values(t)));
    const offered = tables.filter(t => uf in t);
    return offered.length ? sum(offered.map(t => t[uf])) : null;
  }

  function courtStats(parts, contest, job, today) {
    return Object.keys(COURTS).map(uf => {
      const published = byJob(parts.published, job).filter(r => r.uf === uf);
      const active = published.filter(r => !isUndone(r));
      const last = lastDate(published);
      return {
        uf, name: COURTS[uf], published: published.length, active: active.length,
        analista: byJob(active, 'analista').length,
        tecnico: byJob(active, 'tecnico').length,
        undone: published.length - active.length,
        vacancies: vacancies(contest, job, uf),
        last, silentDays: last ? daysBetween(last, today) : null,
      };
    });
  }

  // ---------- ranking position ----------
  // Dates on which the highest classification stated in the acts went up.
  function rankingRecords(records) {
    const out = [];
    let max = 0;
    records.filter(r => r.classificacao > 0 && r.data)
      .sort((a, b) => a.data.localeCompare(b.data) || a.classificacao - b.classificacao)
      .forEach(r => {
        if (r.classificacao <= max) return;
        max = r.classificacao;
        if (out.length && out[out.length - 1].date === r.data) out.pop();
        out.push({ rank: max, date: r.data });
      });
    return out;
  }

  // Where position n stands. Two numbers are needed: many acts do not state the
  // classification, so the highest one stated can be far below the real queue
  // (TRE-MA: highest stated 8th, 13 already called). "missing" is a floor.
  function positionStatus(records, n) {
    const top = rankingRecords(records).pop() || null;
    const published = records.length;
    const reached = Math.max(top ? top.rank : 0, published);
    const status = !published ? 'none'
      : top && n <= top.rank ? 'reached'
      : n <= published ? 'unclear' : 'ahead';
    return { status, top, published, missing: status === 'ahead' ? n - reached : 0 };
  }

  // ---------- since the last visit ----------
  const snapshot = (records, at) => ({
    at, keys: records.map(recordKey), undone: records.filter(isUndone).map(recordKey),
  });
  function visitDiff(seen, records) {
    if (!seen || !Array.isArray(seen.keys)) return { added: [], undone: [] };
    // A name fixed by the gazette is the same nomination under a new spelling.
    const has = (set, r) => set.has(recordKey(r)) || (!!r.nome_publicado && set.has(keyWith(r, r.nome_publicado)));
    const keys = new Set(seen.keys), undone = new Set(seen.undone || []);
    return {
      added: records.filter(r => !has(keys, r)),
      undone: records.filter(r => has(keys, r) && isUndone(r) && !has(undone, r)),
    };
  }

  // ---------- contest validity ----------
  function validity(contest, job, today) {
    const v = contest?.validade, item = v?.[job];
    if (!item) return null;
    const end = addYears(item.homologacao, v.anos * (v.prorrogado ? 2 : 1));
    const total = daysBetween(item.homologacao, end), left = daysBetween(today, end);
    return {
      job, start: item.homologacao, end, left, extended: !!v.prorrogado, edital: item.edital, url: item.url,
      elapsed: Math.min(1, Math.max(0, 1 - left / total)),
    };
  }

  // ---------- headline ----------
  function headline(active, today, job) {
    const noun = job ? ` de ${JOBS[job]}` : '';
    const date = lastDate(active.filter(r => r.data <= today));
    const records = date ? active.filter(r => r.data === date) : [];
    if (!records.length) return { isToday: false, date: '', records, text: `Nenhuma convocação${noun} até agora.` };
    const count = {};
    records.forEach(r => { count[r.uf] = (count[r.uf] || 0) + 1; });
    const courts = Object.entries(count).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
    const where = courts.length > 3 ? `, em ${courts.length} tribunais`
      : courts.length === 1 ? `, no ${courtShort(courts[0][0])}`
      : `: ${joinPt(courts.map(([uf, n]) => `${n} no ${courtShort(uf)}`))}`;
    const isToday = date === today, n = records.length;
    const text = isToday
      ? `Hoje ${n === 1 ? 'saiu' : 'saíram'} ${plural(n, 'convocação', 'convocações')}${noun}${where}.`
      : `Nenhuma convocação${noun} hoje. ${n === 1 ? 'A última saiu' : `As últimas ${n} saíram`} ${ago(daysBetween(date, today))}${where}.`;
    return { isToday, date, records, text };
  }

  // ---------- list ----------
  function filterList(records, f) {
    const q = norm((f.q || '').trim());
    return records.filter(r =>
      (f.undone || !isUndone(r)) &&
      (!f.uf || r.uf === f.uf) &&
      (!f.job || jobOf(r) === f.job) &&
      (!f.month || (r.data || '').slice(0, 7) === f.month) &&
      // The spelling of the original act also finds the person.
      (!q || norm(r.nome).includes(q) || norm(r.nome_publicado).includes(q)));
  }
  function sortList(records, column, dir) {
    const value = r => column === 'classificacao' ? (r.classificacao || null) : (norm(String(r[column] || '')) || null);
    return records.slice().sort((a, b) => {
      const x = value(a), y = value(b);
      if (x === null || y === null) return (x === null) - (y === null); // blanks last, both ways
      return (x > y ? 1 : x < y ? -1 : 0) * dir;
    });
  }
  function reusedText(r) {
    const a = r.aproveitamento;
    if (!a) return '';
    return a.tipo === 'outro_orgao'
      ? `Nomeado pelo ${a.orgao} com a lista do ${courtShort(r.uf)} do concurso unificado`
      : `Candidato do concurso do ${a.orgao}, nomeado pelo ${courtShort(r.uf)}`;
  }
  function toCsv(records) {
    const head = ['Nome', 'UF', 'Órgão', 'Cargo', 'Especialidade', 'Data', 'Portaria', 'Link',
      'Situação', 'Sem efeito em', 'Motivo', 'Ato que desfez', 'Nome no ato original',
      'Texto corrigido em', 'Aproveitamento (fora das contas)', 'Classificação'];
    // A leading = + - @ would run as a formula when the file opens in Excel.
    const cell = v => `"${String(v ?? '').replace(/^(?=[=+\-@\t\r])/, "'").replace(/"/g, '""')}"`;
    const rows = records.map(r => [r.nome, r.uf, r.orgao, r.cargo, r.especialidade, r.data_br, r.portaria, r.url,
      isUndone(r) ? 'Tornada sem efeito' : 'Em vigor', r.sem_efeito_em_br, r.sem_efeito_motivo, r.sem_efeito_ato,
      r.nome_publicado, r.corrigido_em_br, reusedText(r), r.classificacao || ''].map(cell).join(','));
    return '\ufeff' + [head.join(','), ...rows].join('\n'); // BOM: accents in Excel
  }

  // ---------- address (#/lista?uf=SP&mes=2026-08) ----------
  function parseRoute(hash) {
    const raw = (hash || '').replace(/^#\/?/, '');
    if (COURTS[raw.toUpperCase()]) return { view: 'tribunal', uf: raw.toUpperCase(), params: {} }; // old links: #SP
    const [path, query] = raw.split('?');
    const [view, arg] = path.split('/');
    const params = Object.fromEntries(new URLSearchParams(query || ''));
    if (view === 'tribunal') {
      const uf = (arg || '').toUpperCase();
      return COURTS[uf] ? { view, uf, params } : { view: 'tribunais', params };
    }
    return { view: VIEWS.includes(view) ? view : 'geral', params };
  }
  function formatRoute(view, params = {}, uf) {
    const query = new URLSearchParams(Object.entries(params).filter(([, v]) => v)).toString();
    return `#/${view}${uf ? '/' + uf : ''}${query ? '?' + query : ''}`;
  }

  return {
    COURTS, JOBS, MONTHS, norm, esc, h, Html, safeUrl, plural, joinPt, courtShort,
    isoInBrasilia, br, daysBetween, addDays, addYears, monthLabel, ago,
    jobOf, isUndone, recordKey, split, byJob, lastDate, monthSeries, pace, median, undoneStats, dateOver,
    vacancies, courtStats, rankingRecords, positionStatus, snapshot, visitDiff, validity, headline,
    filterList, sortList, reusedText, toCsv, parseRoute, formatRoute,
  };
});
