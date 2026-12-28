/* The page: loads the data, keeps the state and draws the views.
 * Rules and counts live in core.js (tested); charts live in charts.js. */
(function () {
  'use strict';
  const { h, br, plural, courtShort, safeUrl, jobOf, isUndone, COURTS, JOBS } = Core;
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
  const VERSION = new URL(document.currentScript.src).searchParams.get('v');
  const SITE = 'https://alexandereis.github.io/tse-dashboard/';
  const ROBOT_API = 'https://api.github.com/repos/alexandereis/tse-dashboard/actions/workflows/update.yml/runs?per_page=1&status=completed&branch=main';
  const PAGE_SIZE = 25, REFRESH_MS = 5 * 60 * 1000;
  const HERO_LIMIT = 8;

  // Visitor preferences stay in this browser; nothing is sent anywhere.
  const store = {
    get(key, fallback) {
      try { const v = localStorage.getItem(key); return v === null ? fallback : JSON.parse(v); } catch (e) { return fallback; }
    },
    set(key, value) { try { localStorage.setItem(key, JSON.stringify(value)); } catch (e) { /* private mode */ } },
  };

  const state = {
    parts: null, updatedAt: null, contest: null, robot: null, today: Core.isoInBrasilia(new Date()),
    route: Core.parseRoute(location.hash), job: '',
    sort: { column: 'data', dir: -1 }, courtSort: { column: 'active', dir: -1 }, page: 1,
    following: store.get('seguindo', []).filter(uf => COURTS[uf]), diff: { added: [], undone: [] },
  };
  const view = $('#view');
  const go = (name, params, uf) => { location.hash = Core.formatRoute(name, params, uf); };
  const inJob = records => Core.byJob(records, state.job);
  const jobSuffix = () => state.job ? ` de ${JOBS[state.job]}` : '';

  // ---------- small pieces ----------
  const dot = r => h`<i class="dot ${jobOf(r)}${isUndone(r) ? ' undone' : ''}"></i>`;
  const jobLabel = r => h`<span class="job">${dot(r)}${JOBS[jobOf(r)]}</span>`;
  const rank = r => r.classificacao ? h`${r.classificacao}º` : h`<span class="none" title="A portaria não informa a classificação">não informada</span>`;
  const act = (url, label) => safeUrl(url)
    ? h`<a href="${safeUrl(url)}" target="_blank" rel="noopener">${label || 'Ver portaria'}</a>` : h`${label || ''}`;
  const actName = s => (s || '').replace(/^PORTARIA/, 'Portaria').replace(/^ATO/, 'Ato');
  const courtLink = uf => h`<a href="${Core.formatRoute('tribunal', {}, uf)}">${courtShort(uf)}</a>`;
  const keepCourts = text => text.split(/(TRE-[A-Z]{2})/).map((part, i) => i % 2 ? h`<span class="nowrap">${part}</span>` : part);
  const when = iso => {
    const d = new Date(iso);
    if (isNaN(d)) return '';
    const day = Core.isoInBrasilia(d), days = Core.daysBetween(day, state.today);
    const time = d.toLocaleTimeString('pt-BR', { timeZone: 'America/Sao_Paulo', hour: '2-digit', minute: '2-digit' });
    return `${days === 0 ? 'hoje' : days === 1 ? 'ontem' : 'em ' + br(day)} às ${time}`;
  };

  // Never visibility:hidden: a screen reader skips a live region that is hidden
  // at the moment its text changes.
  function toast(message) {
    const el = $('#toast');
    el.textContent = message;
    el.classList.add('on');
    clearTimeout(toast.timer);
    toast.timer = setTimeout(() => {
      el.classList.remove('on');
      toast.timer = setTimeout(() => { el.textContent = ''; }, 300);
    }, 6000);
  }

  // "Data updated" only moves when something new is found, so on a quiet week
  // it looks like the dashboard stopped. What the visitor needs to know is when
  // the robot last READ the gazette, and GitHub tells that for free.
  function robotLine() {
    if (!state.robot) return h`Dados atualizados ${when(state.updatedAt)}.`;
    return state.robot.ok
      ? h`O robô leu o Diário Oficial ${when(state.robot.at)}.`
      : h`<strong class="warn">A última leitura do Diário Oficial falhou</strong> (${when(state.robot.at)}). Pode haver convocação nova que ainda não está aqui.`;
  }

  // ---------- overview ----------
  function callItem(r) {
    return h`<li>${dot(r)}<div><strong>${r.nome}</strong>
      <span>${JOBS[jobOf(r)]}, ${courtLink(r.uf)}${r.classificacao ? h`, <span class="nowrap">${r.classificacao}º lugar</span>` : ''}</span></div>
      ${act(r.url, actName(r.portaria))}</li>`;
  }

  function visitBlock() {
    const { added, undone } = state.diff;
    if (!added.length && !undone.length) return '';
    const seen = store.get('visto');
    const names = list => list.slice(0, 6).map(r => h`<li>${dot(r)}<strong>${r.nome}</strong> <span>${JOBS[jobOf(r)]}, ${courtLink(r.uf)}, ${br(isUndone(r) && r.sem_efeito_em || r.data)}</span></li>`);
    const more = list => list.length > 6 && h`<li class="more">e mais ${list.length - 6}</li>`;
    return h`<section class="visit" aria-labelledby="visitTitle">
      <div class="head"><h2 id="visitTitle">Desde a sua última visita${seen?.at ? `, em ${br(seen.at)}` : ''}</h2>
        <button type="button" class="button" data-do="seen">Marcar como vistas</button></div>
      <div class="columns">
        ${added.length > 0 && h`<div><h3>${plural(added.length, 'convocação nova', 'convocações novas')}</h3><ul class="names">${names(added)}${more(added)}</ul></div>`}
        ${undone.length > 0 && h`<div><h3>${plural(undone.length, 'nomeação desfeita', 'nomeações desfeitas')}</h3><ul class="names">${names(undone)}${more(undone)}</ul></div>`}
      </div>
    </section>`;
  }

  function followBlock(stats) {
    if (!state.following.length) return '';
    return h`<section class="following" aria-labelledby="followTitle"><h2 id="followTitle">Tribunais que você segue</h2>
      <ul>${state.following.map(uf => stats.find(c => c.uf === uf)).map(c => h`<li><a href="${Core.formatRoute('tribunal', {}, c.uf)}"><strong>${courtShort(c.uf)}</strong>
        <span>${c.active} em vigor</span> <span>${c.last ? `última ${Core.ago(c.silentDays)}` : 'ainda sem convocação'}</span></a></li>`)}</ul></section>`;
  }

  // Sentences instead of more tiles: each one states what changed and compared
  // with what, and all of them follow the job chosen at the top.
  function facts(parts, stats) {
    const out = [];
    const p = Core.pace(parts.published, state.today);
    if (p.change !== null) out.push({
      title: Math.abs(p.change) < 5 ? 'O ritmo está estável'
        : `O ritmo ${p.change < 0 ? 'caiu' : 'subiu'} ${Math.abs(p.change)}% em ${p.days} dias`,
      text: h`Foram ${plural(p.current, 'convocação', 'convocações')} nos últimos ${p.days} dias, contra ${p.previous} nos ${p.days} anteriores.`,
    });
    const places = Core.vacancies(state.contest, state.job);
    if (places) {
      const n = parts.published.length, over = Core.dateOver(parts.published, places);
      out.push({
        title: over ? `Já chamaram ${(n / places).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} vezes as vagas do edital`
          : `Faltam ${places - n} convocações para chegar às vagas do edital`,
        text: h`O edital abriu ${places} vagas${state.job ? jobSuffix() : ' de TI'}, e já saíram ${n} convocações.${over && ` A marca foi passada em ${br(over)}.`}`,
      });
    }
    const u = Core.undoneStats(parts);
    if (u.n) out.push({
      title: `1 em cada ${u.oneIn} convocações foi desfeita`,
      text: h`Foram ${u.n} de ${u.total}. Metade caiu em até ${plural(u.medianDays, 'dia', 'dias')}${u.reasons[0].reason && `, e o motivo mais declarado é ${u.reasons[0].reason.toLowerCase()} (${u.reasons[0].n})`}. <a href="#/movimentacoes">Ver todas</a>`,
    });
    const silent = stats.filter(c => c.last).sort((a, b) => b.silentDays - a.silentDays).slice(0, 3);
    if (silent.length) out.push({
      title: `${courtShort(silent[0].uf)} não chama${state.job ? jobSuffix().replace(' de', '') : ''} há ${plural(silent[0].silentDays, 'dia', 'dias')}`,
      text: h`É o tribunal parado há mais tempo.${silent.length > 2 && h` Depois vêm ${courtLink(silent[1].uf)} (${silent[1].silentDays} dias) e ${courtLink(silent[2].uf)} (${silent[2].silentDays}).`}`,
    });
    return h`<section aria-labelledby="factsTitle"><h2 id="factsTitle">O que os números mostram</h2>
      <div class="facts">${out.map(f => h`<div><h3>${f.title}</h3><p>${f.text}</p></div>`)}</div></section>`;
  }

  // Tile map: [column, row]. The TSE is not a state, so it sits apart.
  const TILES = {
    TSE: [0, 0], RR: [3, 0], AP: [4, 0], AM: [2, 1], PA: [3, 1], MA: [4, 1], CE: [5, 1], RN: [6, 1],
    AC: [1, 2], RO: [2, 2], TO: [3, 2], PI: [4, 2], PE: [5, 2], PB: [6, 2],
    MT: [2, 3], GO: [3, 3], BA: [4, 3], SE: [5, 3], AL: [6, 3], MS: [2, 4], DF: [3, 4], MG: [4, 4], ES: [5, 4],
    SP: [3, 5], RJ: [4, 5], PR: [3, 6], SC: [3, 7], RS: [3, 8],
  };
  const BINS = [[1, '1 a 5'], [6, '6 a 10'], [11, '11 a 20'], [21, '21 ou mais']];
  const bin = n => BINS.filter(([from]) => n >= from).length;
  function map(stats) {
    return h`<section aria-labelledby="mapTitle"><h2 id="mapTitle">Onde já chamaram</h2>
      <p class="hint">Nomeações${jobSuffix()} em vigor em cada tribunal. Escolha um para abrir a ficha.</p>
      <div class="map ${state.job}">${stats.map(c => h`<a class="b${bin(c.active)}" style="grid-area:${TILES[c.uf][1] + 1}/${TILES[c.uf][0] + 1}"
        href="${Core.formatRoute('tribunal', {}, c.uf)}" title="${c.name}: ${c.active}" aria-label="${c.name}: ${plural(c.active, 'nomeação', 'nomeações')} em vigor"><b>${c.uf}</b><span>${c.active}</span></a>`)}</div>
      <ul class="legend map ${state.job}">${c0(stats)}${BINS.map(([, label], i) => h`<li><i class="b${i + 1}"></i>${label}</li>`)}</ul>
    </section>`;
  }
  const c0 = stats => stats.some(c => !c.active) && h`<li><i class="b0"></i>nenhuma</li>`;

  function validityBlock() {
    const c = state.contest;
    const items = (state.job ? [state.job] : ['tecnico', 'analista']).map(j => Core.validity(c, j, state.today)).filter(Boolean);
    if (!items.length) return '';
    return h`<section aria-labelledby="validTitle"><h2 id="validTitle">Até quando vale o concurso</h2>
      <div class="validity">${items.map(v => h`<div>
        <h3><i class="dot ${v.job}"></i>${JOBS[v.job]}</h3>
        <p><strong>${v.left >= 0 ? `Até ${br(v.end)}` : `Venceu em ${br(v.end)}`}</strong> ${v.left === 0 ? 'vence hoje' : v.left > 0 && `${v.left === 1 ? 'falta' : 'faltam'} ${plural(v.left, 'dia', 'dias')}`}</p>
        <div class="meter ${v.job}"><i style="width:${(v.elapsed * 100).toFixed(1)}%"></i></div>
        <p class="hint">Homologado em ${br(v.start)} (<a href="${safeUrl(v.url)}" target="_blank" rel="noopener">${v.edital}</a>).</p>
      </div>`)}</div>
      <p class="hint">São ${items[0].extended ? 'quatro anos, já com a prorrogação' : 'dois anos, que o TSE pode prorrogar uma vez por mais dois'} (<a href="${safeUrl(c.validade.regra_url)}" target="_blank" rel="noopener">item 14.29 do edital</a>).
        ${!items[0].extended && h`Nenhuma prorrogação publicada até o ${c.ultimo_edital_conferido} (<a href="${safeUrl(c.validade.editais_url)}" target="_blank" rel="noopener">editais no site do TSE</a>).`}</p>
    </section>`;
  }

  const running = (records, job) => {
    const by = {};
    Core.byJob(records, job).forEach(r => { if (r.data) by[r.data] = (by[r.data] || 0) + 1; });
    let value = 0;
    return { id: job, name: JOBS[job], points: Object.keys(by).sort().map(date => ({ date, value: value += by[date] })) };
  };

  const dotLegend = () => h`<ul class="legend">
    ${state.job !== 'tecnico' && h`<li><i class="dot analista"></i>Analista</li>`}
    ${state.job !== 'analista' && h`<li><i class="dot tecnico"></i>Técnico</li>`}
    <li><i class="dot undone"></i>Depois tornada sem efeito</li></ul>`;

  function monthTable(series) {
    return h`<details><summary>Ver os números em tabela</summary><div class="scroll"><table class="plain">
      <thead><tr><th scope="col">Mês</th><th scope="col">Analista</th><th scope="col">Técnico</th><th scope="col">Sem efeito</th><th scope="col">Total</th></tr></thead>
      <tbody>${series.slice().reverse().map(m => h`<tr><th scope="row">${Core.monthLabel(m.month)}</th><td>${m.analista}</td><td>${m.tecnico}</td><td>${m.undone}</td><td>${m.total}</td></tr>`)}</tbody>
    </table></div></details>`;
  }

  function overview() {
    const parts = jobParts();
    const stats = Core.courtStats(state.parts, state.contest, state.job, state.today);
    const head = Core.headline(parts.active, state.today, state.job);
    const series = Core.monthSeries(parts.published, state.today);
    const places = Core.vacancies(state.contest, state.job);
    const month = head.date.slice(0, 7);
    view.innerHTML = h`
      <section class="hero">
        <div>
          <h1>${keepCourts(head.text)}</h1>
          <p class="status">${robotLine()}</p>
          <dl class="figures">
            <div><dt>em vigor</dt><dd>${parts.active.length}</dd></div>
            <div><dt>já publicadas</dt><dd>${parts.published.length}</dd></div>
            <div><dt><a href="#/movimentacoes">sem efeito</a></dt><dd>${parts.undone.length}</dd></div>
            ${places > 0 && h`<div><dt>vagas no edital</dt><dd>${places}</dd></div>`}
          </dl>
          ${parts.reused.length > 0 && h`<p class="hint">Outras ${parts.reused.length} são de <a href="#/lista">aproveitamento</a> e ficam fora da conta.</p>`}
        </div>
        ${head.records.length > 0 && h`<div class="calls">
          <h2>${head.isToday ? 'Convocações de hoje' : `Convocações de ${br(head.date)}`}</h2>
          <ul>${head.records.slice(0, HERO_LIMIT).map(callItem)}</ul>
          <p class="row"><button type="button" class="button" data-do="share">Compartilhar imagem</button>
            ${head.records.length > HERO_LIMIT && h`<span>E mais ${head.records.length - HERO_LIMIT} neste dia. <a href="${Core.formatRoute('lista', { mes: month })}">Ver a lista do mês</a></span>`}</p>
        </div>`}
      </section>
      ${visitBlock()}
      ${followBlock(stats)}
      <section aria-labelledby="dotsTitle">
        <div class="head"><h2 id="dotsTitle">Cada ponto é uma pessoa convocada</h2>${dotLegend()}</div>
        <p class="hint">Por mês de publicação. Escolha um mês para abrir a lista; com o mouse, cada ponto mostra quem é.</p>
        <div class="chart" id="dots"></div>
        ${monthTable(series)}
      </section>
      <div class="split">${map(stats)}<div class="side">${facts(parts, stats)}${validityBlock()}</div></div>
      <section aria-labelledby="lineTitle"><h2 id="lineTitle">Total de convocações ao longo do tempo</h2>
        <p class="hint">Tudo o que já foi publicado, somado dia a dia.</p>
        <div class="chart" id="lines"></div></section>`;
    draw = () => {
      Charts.dots($('#dots'), series, { href: m => Core.formatRoute('lista', { mes: m.month, se: '1' }) });
      Charts.lines($('#lines'), (state.job ? [state.job] : ['tecnico', 'analista']).map(j => running(parts.published, j)), { today: state.today });
    };
  }

  // ---------- courts ----------
  const COURT_COLUMNS = [['name', 'Tribunal', 1], ['active', 'Em vigor', -1], ['undone', 'Sem efeito', -1],
    ['vacancies', 'Vagas no edital', -1], ['last', 'Última convocação', -1]];
  const vacancyCell = n => n === null ? h`<span class="none" title="O edital não ofereceu o cargo neste tribunal">fora do edital</span>`
    : n === 0 ? h`<span class="none" title="O edital previa só cadastro de reserva">só cadastro</span>` : n;

  const sortButton = (column, label, sort, name) => h`<th scope="col" aria-sort="${sort.column === column ? (sort.dir > 0 ? 'ascending' : 'descending') : 'none'}">
    <button type="button" data-${name}="${column}">${label}</button></th>`;

  function courts() {
    const stats = Core.courtStats(state.parts, state.contest, state.job, state.today);
    const { column, dir } = state.courtSort;
    const value = c => c[column] ?? -1;
    const rows = stats.slice().sort((a, b) => (typeof value(a) === 'string' || typeof value(b) === 'string'
      ? String(value(a)).localeCompare(String(value(b)), 'pt-BR') : value(a) - value(b)) * dir || a.name.localeCompare(b.name, 'pt-BR'));
    const top = Math.max(1, ...stats.map(c => c.active));
    const missing = stats.filter(c => !c.published);
    view.innerHTML = h`<h1>Tribunais</h1>
      <p class="lead">${missing.length ? h`Ainda não convocaram${state.job ? jobSuffix().replace(' de', '') : ''}: ${Core.joinPt(missing.map(c => courtShort(c.uf)))}.`
        : `Os 28 órgãos da Justiça Eleitoral já convocaram${state.job ? jobSuffix().replace(' de', '') : ' em TI'}.`}</p>
      <table class="courts"><thead><tr>${COURT_COLUMNS.map(([c, label]) => sortButton(c, label, state.courtSort, 'courtsort'))}</tr></thead>
      <tbody>${rows.map(c => h`<tr>
        <th scope="row"><a href="${Core.formatRoute('tribunal', {}, c.uf)}">${c.name}</a>${c.uf !== 'TSE' && h` <span class="uf">${courtShort(c.uf)}</span>`}</th>
        <td class="barcell" data-label="Em vigor"><b>${c.active}</b><span class="stack" style="width:${c.active / top * 100}%" title="${c.analista} de Analista, ${c.tecnico} de Técnico">
          ${c.analista > 0 && h`<i class="analista" style="flex:${c.analista}"></i>`}${c.tecnico > 0 && h`<i class="tecnico" style="flex:${c.tecnico}"></i>`}</span></td>
        <td data-label="Sem efeito">${c.undone}</td>
        <td data-label="Vagas no edital">${vacancyCell(c.vacancies)}</td>
        <td data-label="Última">${c.last ? h`${br(c.last)} <span class="ago">${Core.ago(c.silentDays)}</span>` : h`<span class="none">nenhuma</span>`}</td></tr>`)}</tbody></table>
      <ul class="legend"><li><i class="dot analista"></i>Analista</li><li><i class="dot tecnico"></i>Técnico</li></ul>`;
  }

  // ---------- one court ----------
  function positionAnswer(uf) {
    const saved = store.get('posicao');
    if (!saved || saved.uf !== uf || !(saved.n > 0)) return '';
    const records = Core.byJob(state.parts.published, saved.job).filter(r => r.uf === uf);
    const s = Core.positionStatus(records, saved.n), job = JOBS[saved.job], court = courtShort(uf);
    const calls = `${plural(s.published, 'convocação', 'convocações')} de ${job}`;
    const top = s.top && `A maior classificação informada numa portaria é o ${s.top.rank}º, em ${br(s.top.date)}.`;
    return {
      none: h`<p><strong>O ${court} ainda não convocou ninguém para ${job}.</strong></p>`,
      reached: h`<p><strong>A chamada já passou do ${saved.n}º lugar.</strong> ${top} Procure seu nome na lista abaixo e confira na portaria.</p>`,
      unclear: h`<p><strong>Pode já ter chegado a sua vez.</strong> O ${court} publicou ${calls}, número maior que a sua posição, mas nem toda portaria diz a classificação. ${top} Procure seu nome na lista abaixo.</p>`,
      ahead: h`<p><strong>Faltam pelo menos ${plural(s.missing, 'convocação', 'convocações')} até o ${saved.n}º lugar.</strong> O ${court} publicou ${calls}. ${top}</p>`,
    }[s.status];
  }

  function court(uf) {
    const jobs = state.job ? [state.job] : ['analista', 'tecnico'];
    const published = inJob(state.parts.published).filter(r => r.uf === uf);
    const active = published.filter(r => !isUndone(r));
    const listed = Core.sortList(inJob(state.parts.all).filter(r => r.uf === uf), 'data', -1);
    const follows = state.following.includes(uf);
    const saved = store.get('posicao');
    const mine = saved?.uf === uf ? saved : null;
    const last = Core.lastDate(published);
    const series = published.length ? alignMonths(Core.monthSeries(published, state.today)) : [];
    view.innerHTML = h`
      <p class="back"><a href="#/tribunais">Todos os tribunais</a></p>
      <div class="head"><h1>${uf === 'TSE' ? 'TSE' : `TRE-${uf}, ${COURTS[uf]}`}</h1>
        <button type="button" class="button" data-do="follow" data-uf="${uf}" aria-pressed="${follows}">${follows ? 'Seguindo' : 'Seguir este tribunal'}</button></div>
      <p class="lead">${last ? `${plural(active.length, 'nomeação', 'nomeações')}${jobSuffix()} em vigor. A última saiu ${Core.ago(Core.daysBetween(last, state.today))}${last === state.today ? '' : `, em ${br(last)}`}.`
        : `Nenhuma convocação${jobSuffix()} até agora.`}</p>
      <div class="split even">
        <section aria-labelledby="sumTitle"><h2 id="sumTitle">Resumo por cargo</h2>
          <table class="plain summary"><thead><tr><th scope="col"><span class="sr">Medida</span></th>${jobs.map(j => h`<th scope="col"><i class="dot ${j}"></i>${JOBS[j]}</th>`)}</tr></thead>
          <tbody>${summaryRows(uf, jobs)}</tbody></table></section>
        <section aria-labelledby="posTitle"><h2 id="posTitle">Sua posição na fila</h2>
          <form id="position" class="row">
            <label>Cargo <select name="job">${Object.entries(JOBS).map(([j, label]) => h`<option value="${j}" ${(mine ? mine.job === j : state.job === j) ? h`selected` : ''}>${label}</option>`)}</select></label>
            <label>Classificação <input name="n" type="number" min="1" max="9999" inputmode="numeric" required value="${mine?.n || ''}" /></label>
            <button class="button">Comparar</button></form>
          <div id="answer" aria-live="polite">${positionAnswer(uf)}</div>
          <p class="hint">É uma referência, não uma previsão. O edital alterna a lista geral com as de pessoas com deficiência, negras e indígenas, cada uma com numeração própria. A posição fica só neste navegador.</p></section>
      </div>
      ${series.length > 0 && h`<section aria-labelledby="dotsTitle"><div class="head"><h2 id="dotsTitle">Convocações por mês</h2>${dotLegend()}</div>
        <div class="chart" id="dots"></div></section>`}
      <section aria-labelledby="peopleTitle"><h2 id="peopleTitle">Quem já foi convocado</h2>
        ${listed.length ? peopleTable(listed, { court: false }) : h`<p>Ninguém ainda.</p>`}</section>`;
    draw = () => {
      if (series.length) Charts.dots($('#dots'), series, { maxHeight: 130, href: m => Core.formatRoute('lista', { uf, mes: m.month, se: '1' }) });
    };
  }
  // Every court on the same calendar as the whole contest, so that a long
  // silence at the start is visible and courts can be compared.
  function alignMonths(series) {
    const all = Core.monthSeries(state.parts.published, state.today);
    return all.map(m => series.find(s => s.month === m.month) || { month: m.month, records: [], total: 0, analista: 0, tecnico: 0, undone: 0 });
  }
  function summaryRows(uf, jobs) {
    const data = jobs.map(j => {
      const list = Core.byJob(state.parts.published, j).filter(r => r.uf === uf);
      const undone = list.filter(isUndone).length;
      return { active: list.length - undone, published: list.length, undone, places: Core.vacancies(state.contest, j, uf), ranks: Core.rankingRecords(list), last: Core.lastDate(list) };
    });
    const row = (label, cell) => h`<tr><th scope="row">${label}</th>${data.map(d => h`<td>${cell(d)}</td>`)}</tr>`;
    return [
      row('Em vigor', d => h`<b>${d.active}</b>`), row('Já publicadas', d => d.published), row('Tornadas sem efeito', d => d.undone),
      row('Vagas no edital', d => vacancyCell(d.places)),
      row('Maior classificação informada', d => d.ranks.length ? h`${d.ranks[d.ranks.length - 1].rank}º` : h`<span class="none">não informada</span>`),
      row('Como ela avançou', d => d.ranks.length > 1 ? d.ranks.slice(-3).map((x, i) => h`${i > 0 && h`<br>`}<span class="nowrap">${x.rank}º em ${br(x.date)}</span>`) : h`<span class="none">sem histórico</span>`),
      row('Última convocação', d => d.last ? br(d.last) : h`<span class="none">nenhuma</span>`),
    ];
  }

  // ---------- people ----------
  function badges(r) {
    return h`${isUndone(r) && h` <span class="tag" title="${[r.sem_efeito_motivo, actName(r.sem_efeito_ato), br(r.sem_efeito_em)].filter(Boolean).join(', ')}">sem efeito</span>`}${
      r.aproveitamento && h` <span class="tag" title="${Core.reusedText(r)}. Fora das contas do painel.">aproveitamento, ${(r.aproveitamento.tipo === 'outro_orgao' ? '' : 'concurso ') + r.aproveitamento.orgao}</span>`}`;
  }
  // The gazette fixes a misspelled name by republishing the act: same
  // nomination, same date, plus a link to the corrected text.
  function correction(r) {
    if (!safeUrl(r.corrigido_url)) return '';
    return h`<br><a class="minor" href="${safeUrl(r.corrigido_url)}" target="_blank" rel="noopener"
      title="Texto corrigido em ${r.corrigido_em_br || ''}${r.nome_publicado ? `. Saiu como “${r.nome_publicado}”` : ''}">${r.corrigido_tipo === 'retificacao' ? 'retificação' : 'republicação'}</a>`;
  }
  const PEOPLE_COLUMNS = [['nome', 'Nome'], ['uf', 'Tribunal'], ['cargo', 'Cargo'], ['classificacao', 'Classificação'], ['data', 'Data']];
  function peopleTable(rows, { court: showCourt = true, sortable = false } = {}) {
    const columns = PEOPLE_COLUMNS.filter(([c]) => showCourt || c !== 'uf');
    return h`<table class="people"><thead><tr>
      ${columns.map(([c, label]) => sortable ? sortButton(c, label, state.sort, 'sort') : h`<th scope="col">${label}</th>`)}<th scope="col">Diário Oficial</th></tr></thead>
      <tbody>${rows.map(r => h`<tr class="${isUndone(r) ? 'off' : ''}">
        <th scope="row"><span class="name">${r.nome}</span>${badges(r)}</th>
        ${showCourt && h`<td data-label="Tribunal">${courtLink(r.uf)}</td>`}
        <td data-label="Cargo">${jobLabel(r)}</td>
        <td data-label="Classificação" class="${r.classificacao ? '' : 'blank'}">${rank(r)}</td>
        <td data-label="Data">${br(r.data)}</td>
        <td data-label="Diário Oficial">${act(r.url, actName(r.portaria))}${correction(r)}</td></tr>`)}</tbody></table>`;
  }

  const listFilter = () => {
    const p = state.route.params;
    return { uf: COURTS[p.uf] ? p.uf : '', month: p.mes, q: p.q, undone: p.se === '1', job: state.job };
  };
  function list() {
    const f = listFilter();
    const months = [...new Set(state.parts.all.map(r => (r.data || '').slice(0, 7)))].filter(Boolean).sort().reverse();
    const option = (value, label, current) => h`<option value="${value}" ${value === (current || '') ? h`selected` : ''}>${label}</option>`;
    view.innerHTML = h`<h1>Lista completa</h1>
      <form id="filters" class="filters" role="search">
        <label class="grow">Nome <input type="search" name="q" autocomplete="off" value="${f.q || ''}" /></label>
        <label>Tribunal <select name="uf">${option('', 'Todos', f.uf)}${Object.keys(COURTS).map(uf => option(uf, uf === 'TSE' ? 'TSE' : `${uf}, ${COURTS[uf]}`, f.uf))}</select></label>
        <label>Mês <select name="mes">${option('', 'Todos', f.month)}${months.map(m => option(m, Core.monthLabel(m), f.month))}</select></label>
        <button type="button" class="button" data-do="csv">Baixar CSV</button>
        <label class="check"><input type="checkbox" name="se" value="1" ${f.undone ? h`checked` : ''} /> Incluir nomeações tornadas sem efeito</label>
      </form>
      <div id="results"></div>
      <details><summary>Como ler esta lista</summary>
        <p>Quando o Diário republica a portaria para corrigir um nome, a nomeação continua com a <strong>data do ato original</strong>. O link <em>republicação</em>, ao lado da portaria, leva ao texto corrigido, e a busca também acha pela grafia antiga.</p>
        <p>O selo <strong>aproveitamento</strong> marca quem foi nomeado fora do concurso unificado de um tribunal eleitoral: outro órgão usando a lista de um TRE, ou um TRE usando o concurso de outro órgão. Essas nomeações aparecem aqui, mas ficam <strong>fora das contas</strong> do painel.</p>
        <p>A <strong>classificação</strong> só aparece quando a própria portaria informa. Cada lista de cota tem numeração própria, por isso o mesmo número pode se repetir num tribunal.</p>
      </details>`;
    results();
  }

  function results() {
    const el = $('#results');
    if (!el) return;
    const f = listFilter();
    const found = Core.sortList(Core.filterList(state.parts.all, f), state.sort.column, state.sort.dir);
    const pages = Math.max(1, Math.ceil(found.length / PAGE_SIZE));
    state.page = Math.min(state.page, pages);
    const from = (state.page - 1) * PAGE_SIZE, rows = found.slice(from, from + PAGE_SIZE);
    const reused = found.filter(r => r.aproveitamento).length;
    if (!rows.length) {
      // Someone looking for a name seen elsewhere needs an answer, not a blank.
      const hidden = f.undone ? 0 : Core.filterList(state.parts.all, { ...f, undone: true }).length;
      el.innerHTML = h`<div class="empty">${hidden
        ? h`<p>Nenhuma nomeação <strong>em vigor</strong> com esses filtros, mas ${hidden === 1 ? 'há 1 que foi tornada' : `há ${hidden} que foram tornadas`} sem efeito.</p><button type="button" class="button" data-do="showUndone">Mostrar</button>`
        : h`<p>Ninguém com esses filtros${state.job ? `. O painel está mostrando só ${JOBS[state.job]}` : ''}.</p><button type="button" class="button" data-do="clear">Limpar filtros</button>`}</div>`;
      return;
    }
    const window_ = [...new Set([1, state.page - 1, state.page, state.page + 1, pages])].filter(p => p >= 1 && p <= pages).sort((a, b) => a - b);
    el.innerHTML = h`<p class="count" role="status">${plural(found.length, 'nomeação', 'nomeações')}${jobSuffix()}${
      reused > 0 && `, sendo ${reused} de aproveitamento, fora das contas`}. Mostrando ${from + 1} a ${from + rows.length}.</p>
      ${peopleTable(rows, { sortable: true })}
      ${pages > 1 && h`<nav class="pages" aria-label="Páginas da lista">
        <button type="button" data-page="${state.page - 1}" ${state.page === 1 ? h`disabled` : ''}>Anterior</button>
        ${window_.map((p, i) => h`${i > 0 && p - window_[i - 1] > 1 && h`<span>…</span>`}<button type="button" data-page="${p}" ${p === state.page ? h`aria-current="page"` : ''}>${p}</button>`)}
        <button type="button" data-page="${state.page + 1}" ${state.page === pages ? h`disabled` : ''}>Próxima</button></nav>`}`;
  }

  // ---------- undone nominations ----------
  function undoneView() {
    const parts = jobParts(), stats = Core.undoneStats(parts);
    const rows = parts.undone.slice().sort((a, b) => (b.sem_efeito_em || '').localeCompare(a.sem_efeito_em || ''));
    const top = Math.max(1, ...stats.reasons.map(r => r.n));
    view.innerHTML = h`<h1>${plural(stats.n, 'nomeação', 'nomeações')}${jobSuffix()} ${stats.n === 1 ? 'tornada' : 'tornadas'} sem efeito</h1>
      <p class="lead">Nem toda convocação vira posse. Quando a pessoa desiste, perde o prazo ou a portaria sai com erro, o tribunal publica outro ato desfazendo a nomeação. Ela continua entre as <em>já publicadas</em>, mas sai das que estão <em>em vigor</em>.</p>
      ${stats.n > 0 && h`<div class="split even">
        <section aria-labelledby="whyTitle"><h2 id="whyTitle">Motivo declarado no ato</h2>
          <dl class="bars">${stats.reasons.map(r => h`<div><dt>${r.reason || 'Não declarado'}</dt><dd><i class="${r.reason ? '' : 'mute'}" style="width:${r.n / top * 75}%"></i>${r.n}</dd></div>`)}</dl></section>
        <section aria-labelledby="whoTitle"><h2 id="whoTitle">Por que não dizemos quem entrou no lugar</h2>
          <p>O Diário Oficial não publica esse vínculo. Em quase todos os casos o ato só desfaz a nomeação, sem citar substituto, e apontar um nome aqui seria chute nosso.</p>
          <p>Metade das nomeações desfeitas caiu em até <strong>${plural(stats.medianDays, 'dia', 'dias')}</strong> depois de publicada.</p></section></div>`}
      ${rows.length ? h`<table class="people undone-table"><thead><tr><th scope="col">Nome</th><th scope="col">Tribunal</th><th scope="col">Cargo</th><th scope="col">Nomeação</th><th scope="col">Sem efeito</th><th scope="col">Motivo</th></tr></thead>
        <tbody>${rows.map(r => h`<tr><th scope="row"><span class="name">${r.nome}</span>${r.classificacao > 0 && h` <span class="uf">${r.classificacao}º</span>`}</th>
          <td data-label="Tribunal">${courtLink(r.uf)}</td><td data-label="Cargo">${jobLabel(r)}</td>
          <td data-label="Nomeação">${br(r.data)}<br>${act(r.url, actName(r.portaria))}</td>
          <td data-label="Sem efeito">${br(r.sem_efeito_em)}<br>${act(r.sem_efeito_url, actName(r.sem_efeito_ato))}</td>
          <td data-label="Motivo">${r.sem_efeito_motivo || h`<span class="none">não declarado</span>`}</td></tr>`)}</tbody></table>` : ''}`;
  }

  // ---------- drawing ----------
  let draw = null;
  const jobParts = () => Core.split(inJob(state.parts.all));

  function renderFrame() {
    $$('#tabs a').forEach(a => {
      const on = a.dataset.view === state.route.view || (state.route.view === 'tribunal' && a.dataset.view === 'tribunais');
      on ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current');
      if (on) a.parentNode.scrollLeft = a.offsetLeft - a.parentNode.offsetLeft - 24; // phone: tabs scroll sideways
    });
    $$('#jobs [data-count]').forEach(b => { b.textContent = Core.byJob(state.parts.active, b.dataset.count).length; });
    $$('#jobs input').forEach(i => { i.checked = i.value === state.job; });
  }
  function render() {
    if (!state.parts) return;
    draw = null;
    Charts.hideTip();
    renderFrame();
    const { view: name, uf } = state.route;
    ({ geral: overview, tribunais: courts, tribunal: () => court(uf), lista: list, movimentacoes: undoneView })[name]();
    view.removeAttribute('aria-busy');
    if (draw) draw();
  }
  let lastWidth = 0;
  new ResizeObserver(() => {
    if (view.clientWidth === lastWidth) return;
    lastWidth = view.clientWidth;
    if (draw) draw();
  }).observe(view);

  addEventListener('hashchange', () => {
    const before = state.route;
    state.route = Core.parseRoute(location.hash);
    state.page = 1;
    render();
    if (before.view !== state.route.view || before.uf !== state.route.uf) {
      scrollTo(0, 0);
      view.focus({ preventScroll: true }); // screen readers follow the new view
    }
  });

  // ---------- actions ----------
  const setListParams = change => {
    state.route = { view: 'lista', params: { ...state.route.params, ...change } };
    history.replaceState(null, '', Core.formatRoute('lista', state.route.params)); // typing must not fill the history
    state.page = 1;
    results();
  };
  const toggleSort = (sort, column, startsDown) => sort.column === column
    ? { column, dir: -sort.dir } : { column, dir: startsDown ? -1 : 1 };

  const actions = {
    share: shareImage,
    csv() {
      const f = listFilter();
      download(new Blob([Core.toCsv(Core.sortList(Core.filterList(state.parts.all, f), 'data', -1))], { type: 'text/csv;charset=utf-8' }), 'nomeacoes-ti-tse-unificado.csv');
    },
    seen() { rememberVisit(); state.diff = { added: [], undone: [] }; render(); },
    follow(el) {
      const uf = el.dataset.uf, on = !state.following.includes(uf);
      state.following = on ? [...state.following, uf] : state.following.filter(x => x !== uf);
      store.set('seguindo', state.following);
      el.setAttribute('aria-pressed', on);
      el.textContent = on ? 'Seguindo' : 'Seguir este tribunal';
      toast(on ? `${courtShort(uf)} agora aparece na visão geral.` : `Você deixou de seguir o ${courtShort(uf)}.`);
    },
    showUndone() { $('#filters [name=se]').checked = true; setListParams({ se: '1' }); },
    clear() { setJob(''); go('lista'); if (state.route.view === 'lista') { state.route.params = {}; render(); } },
  };

  document.addEventListener('click', e => {
    const el = e.target.closest('[data-do],[data-sort],[data-courtsort],[data-page],[data-skip]');
    if (!el) return;
    const d = el.dataset;
    if (d.do) actions[d.do](el);
    else if (d.sort) { state.sort = toggleSort(state.sort, d.sort, d.sort === 'data'); state.page = 1; results(); $(`[data-sort="${d.sort}"]`).focus(); }
    else if (d.courtsort) {
      state.courtSort = toggleSort(state.courtSort, d.courtsort, COURT_COLUMNS.find(c => c[0] === d.courtsort)[2] < 0);
      courts(); $(`[data-courtsort="${d.courtsort}"]`).focus();
    } else if (d.page) { state.page = +d.page; results(); $('#results').scrollIntoView({ block: 'start' }); }
    else { e.preventDefault(); view.focus(); }
  });
  document.addEventListener('input', e => {
    if (!e.target.closest('#filters')) return;
    const data = new FormData($('#filters'));
    setListParams({ q: data.get('q'), uf: data.get('uf'), mes: data.get('mes'), se: data.get('se') || '' });
  });
  document.addEventListener('submit', e => {
    if (e.target.id === 'filters') e.preventDefault();
    if (e.target.id === 'position') {
      e.preventDefault();
      const data = new FormData(e.target);
      store.set('posicao', { uf: state.route.uf, job: data.get('job'), n: +data.get('n') });
      $('#answer').innerHTML = h`${positionAnswer(state.route.uf)}`;
    }
  });

  function setJob(job) {
    state.job = JOBS[job] ? job : '';
    store.set('cargo', state.job);
    state.page = 1;
  }
  $('#jobs').addEventListener('change', e => { setJob(e.target.value); render(); });

  $('#btnTheme').addEventListener('click', () => {
    const light = document.documentElement.dataset.theme !== 'light';
    document.documentElement.dataset.theme = light ? 'light' : 'dark';
    try { localStorage.setItem('tema', light ? 'claro' : 'escuro'); } catch (e) { /* private mode */ }
  });

  function download(blob, name) {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }

  // ---------- image to share (drawn on a canvas, always on light paper) ----------
  async function shareImage() {
    const head = Core.headline(inJob(state.parts.active), state.today, state.job);
    const css = getComputedStyle(document.documentElement);
    const color = { analista: '#257de0', tecnico: '#f47230' };
    const family = css.getPropertyValue('--font') || 'sans-serif';
    await Promise.allSettled(['800 60px Archivo', '600 34px Archivo', '400 26px Archivo'].map(f => document.fonts.load(f)));
    const W = 1080, M = 72, shown = head.records.slice(0, 12), rest = head.records.length - shown.length;
    const canvas = document.createElement('canvas'), g = canvas.getContext('2d');
    const setFont = (weight, size) => { g.font = `${weight} ${size}px ${family}`; };
    const wrap = (text, width) => text.split(' ').reduce((rows, word) => {
      const row = rows[rows.length - 1], next = row ? `${row} ${word}` : word;
      if (g.measureText(next).width > width && row) rows.push(word); else rows[rows.length - 1] = next;
      return rows;
    }, ['']);
    // "Today" is wrong as soon as the image is forwarded: the picture says the date.
    const title = `${plural(head.records.length, 'convocação', 'convocações')}${state.job ? jobSuffix() : ' de TI'} em ${br(head.date)}`;
    setFont(800, 64);
    const titleRows = wrap(title, W - 2 * M);
    const top = 190 + titleRows.length * 70;
    canvas.width = W;
    canvas.height = top + shown.length * 96 + (rest ? 60 : 0) + 150;
    g.fillStyle = '#ffffff'; g.fillRect(0, 0, W, canvas.height);
    g.fillStyle = '#545d64'; setFont(600, 28); g.fillText('Concurso TSE Unificado, Tecnologia da Informação', M, 104);
    g.fillStyle = '#15191c'; setFont(800, 64); titleRows.forEach((row, i) => g.fillText(row, M, 186 + i * 70));
    shown.forEach((r, i) => {
      const y = top + i * 96;
      g.fillStyle = color[jobOf(r)]; g.beginPath(); g.arc(M + 13, y - 2, 13, 0, 7); g.fill();
      g.fillStyle = '#15191c'; setFont(600, 34);
      let name = r.nome;
      while (g.measureText(name).width > W - 2 * M - 50 && name.includes(' ')) name = name.slice(0, name.lastIndexOf(' ')) + '…';
      g.fillText(name, M + 48, y + 8);
      g.fillStyle = '#545d64'; setFont(400, 26);
      g.fillText(`${JOBS[jobOf(r)]}, ${courtShort(r.uf)}${r.classificacao ? `, ${r.classificacao}º lugar` : ''}, ${actName(r.portaria)}`, M + 48, y + 44);
    });
    g.fillStyle = '#545d64'; setFont(400, 26);
    if (rest) g.fillText(`e mais ${rest} no painel`, M + 48, top + shown.length * 96 + 10);
    const all = inJob(state.parts.published).length, active = inJob(state.parts.active).length;
    g.fillText(`No total, ${all} já publicadas e ${active} em vigor.`, M, canvas.height - 100);
    g.fillText('alexandereis.github.io/tse-dashboard', M, canvas.height - 60);
    const blob = await new Promise(done => canvas.toBlob(done, 'image/png'));
    if (!blob) return toast('Não foi possível gerar a imagem.');
    const file = new File([blob], `convocacoes-tse-ti-${head.date}.png`, { type: 'image/png' });
    if (navigator.canShare?.({ files: [file] })) {
      try { await navigator.share({ files: [file], title }); return; } catch (e) { if (e.name === 'AbortError') return; }
    }
    download(blob, file.name);
    toast('Imagem salva. É só compartilhar.');
  }

  // ---------- alerts ----------
  const canNotify = 'Notification' in window && !/Android|iPhone|iPad/i.test(navigator.userAgent);
  function renderAlerts() {
    const p = canNotify ? Notification.permission : 'unsupported';
    $('#alertsBrowser').innerHTML = h`<h3>Com o painel aberto numa aba</h3>${{
      granted: h`<p>Os avisos do navegador estão ativados. Eles chegam enquanto houver uma aba do painel aberta.</p>`,
      denied: h`<p>Os avisos estão bloqueados para este site. Libere nas permissões do navegador, no cadeado ao lado do endereço.</p>`,
      default: h`<p>O navegador avisa assim que sair convocação nova, enquanto houver uma aba do painel aberta.</p><button type="button" class="button" id="askNotify">Ativar avisos</button>`,
      unsupported: h`<p>Este navegador não mostra avisos do site. No celular, use o feed abaixo.</p>`,
    }[p]}`;
    const ask = $('#askNotify');
    if (ask) ask.onclick = () => Notification.requestPermission().then(renderAlerts);
  }
  $('#btnAlerts').addEventListener('click', () => { renderAlerts(); $('#alerts').showModal(); });
  $('#copyFeed').addEventListener('click', () => {
    navigator.clipboard.writeText(SITE + 'feed.xml').then(() => toast('Endereço do feed copiado.'), () => toast(SITE + 'feed.xml'));
  });
  function notify(records) {
    if (!canNotify || Notification.permission !== 'granted') return;
    const courts = [...new Set(records.map(r => r.uf))]
      .sort((a, b) => state.following.includes(b) - state.following.includes(a)).map(courtShort);
    try {
      const n = new Notification(plural(records.length, 'convocação nova de TI', 'convocações novas de TI'), {
        body: `${Core.joinPt(courts.slice(0, 4))}${courts.length > 4 ? ' e outros' : ''}. Clique para abrir o painel.`,
        icon: 'logo.png', tag: 'tse-update', renotify: true,
      });
      n.onclick = () => { focus(); go('geral'); n.close(); };
    } catch (e) { /* some browsers only allow it from a service worker */ }
  }

  // ---------- data ----------
  async function json(url, options) {
    const r = await fetch(url, options);
    if (!r.ok) throw new Error('HTTP ' + r.status);
    return r.json();
  }
  // The cache buster is on purpose: GitHub Pages keeps files for 10 minutes.
  const fetchData = () => json('data/nomeacoes.json?_=' + Date.now());
  function apply(data) {
    state.parts = Core.split(data.registros || []);
    state.updatedAt = data.atualizado_em;
    state.today = Core.isoInBrasilia(new Date());
  }
  function rememberVisit() { store.set('visto', Core.snapshot(state.parts.published, state.today)); }
  async function readRobot() {
    try {
      const run = (await json(ROBOT_API, { headers: { Accept: 'application/vnd.github+json' } })).workflow_runs?.[0];
      if (run) state.robot = { at: run.updated_at, ok: run.conclusion === 'success' };
    } catch (e) { /* no answer from GitHub: the page shows the date of the data */ }
    const line = $('.status');
    if (line && state.parts) line.innerHTML = h`${robotLine()}`;
  }

  async function refresh() {
    readRobot();
    try {
      const data = await fetchData(), today = Core.isoInBrasilia(new Date());
      if (data.atualizado_em === state.updatedAt) {
        if (today !== state.today) { state.today = today; render(); } // "today" turned while the tab was open
        return;
      }
      const before = Core.snapshot(state.parts.published, '');
      apply(data);
      const { added, undone } = Core.visitDiff(before, state.parts.published);
      state.diff = Core.visitDiff(store.get('visto'), state.parts.published);
      // Whoever is typing in the list or in a form keeps the field and the focus.
      if (state.route.view === 'lista') { renderFrame(); results(); }
      else if (!view.contains(document.activeElement) || document.activeElement === view) render();
      else renderFrame();
      const news = [added.length && plural(added.length, 'convocação nova', 'convocações novas'),
        undone.length && plural(undone.length, 'nomeação desfeita', 'nomeações desfeitas')].filter(Boolean);
      toast(news.length ? `${Core.joinPt(news)}. O painel já está atualizado.` : 'Painel atualizado.');
      if (added.length) notify(added);
    } catch (e) { /* offline: tries again on the next round */ }
  }

  async function start() {
    $('#version').textContent = VERSION;
    setJob(state.route.params.cargo || store.get('cargo', ''));
    readRobot();
    try {
      const [data, contest] = await Promise.all([fetchData(), json(`data/contest.json?v=${VERSION}`).catch(() => null)]);
      state.contest = contest;
      apply(data);
    } catch (e) {
      view.removeAttribute('aria-busy');
      view.innerHTML = h`<h1>Não deu para carregar as convocações</h1><p class="lead">${e.message}. Verifique a conexão e recarregue a página. Se você abriu o arquivo direto do computador, use um servidor local.</p>`;
      return;
    }
    const seen = store.get('visto');
    if (seen) state.diff = Core.visitDiff(seen, state.parts.published); else rememberVisit();
    render();
    setInterval(refresh, REFRESH_MS);
  }
  start();
})();
