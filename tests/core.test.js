// Run: node --test tests/core.test.js
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const C = require('../assets/core.js');

const read = f => fs.readFileSync(path.join(__dirname, '..', f), 'utf8');
const base = JSON.parse(read('data/nomeacoes.json'));
const contest = JSON.parse(read('data/contest.json'));
const rec = (o = {}) => ({ uf: 'SP', cargo: 'Analista Judiciário', nome: 'Fulano', data: '2026-08-10', ...o });
const TEC = 'Técnico Judiciário';

test('totals match the ones written by the collector', () => {
  const p = C.split(base.registros);
  assert.equal(p.active.length, base.total);
  assert.equal(p.published.length, base.total_publicado);
  assert.equal(p.undone.length, base.total_sem_efeito);
  assert.equal(p.reused.length, base.total_aproveitamento);
});

test('"aproveitamento" never enters a count', () => {
  const p = C.split([rec(), rec({ aproveitamento: { tipo: 'outro_orgao', orgao: 'TJDFT' } })]);
  assert.equal(p.published.length, 1);
  assert.equal(C.courtStats(p, contest, '', '2026-12-28').find(c => c.uf === 'SP').published, 1);
});

test('month series keeps the months without nominations and runs up to today', () => {
  const s = C.monthSeries([rec({ data: '2025-12-29' }), rec({ data: '2026-02-03' })], '2026-04-01');
  assert.deepEqual(s.map(m => [m.month, m.total]),
    [['2025-12', 1], ['2026-01', 0], ['2026-02', 1], ['2026-03', 0], ['2026-04', 0]]);
  const real = C.monthSeries(C.split(base.registros).published, '2026-12-28');
  assert.equal(real.reduce((n, m) => n + m.total, 0), base.total_publicado);
  assert.equal(real.reduce((n, m) => n + m.analista + m.tecnico + m.undone, 0), base.total_publicado);
});

test('pace compares two windows of the same size without overlap', () => {
  const on = data => rec({ data });
  const p = C.pace(['2026-12-28', '2026-09-30', '2026-09-29', '2026-07-02', '2026-07-01'].map(on), '2026-12-28');
  assert.equal(p.current, 2);  // 30/09 is day 90, still inside
  assert.equal(p.previous, 2); // 01/07 is day 181, outside both
  assert.equal(C.pace([on('2026-12-28')], '2026-12-28').change, null);
});

test('undone stats: rate, median and "not stated" kept last', () => {
  const u = (days, motivo) => rec({
    situacao: 'sem_efeito', data: '2026-01-01', sem_efeito_em: C.addDays('2026-01-01', days), sem_efeito_motivo: motivo,
  });
  const s = C.undoneStats(C.split([u(10, ''), u(20, ''), u(60, 'Desistência'), rec(), rec(), rec()]));
  assert.equal(s.oneIn, 2);
  assert.equal(s.medianDays, 20);
  assert.deepEqual(s.reasons.map(r => r.reason), ['Desistência', '']);
});

test('vacancies: official totals, reserve list is 0 and job not offered is null', () => {
  assert.equal(C.vacancies(contest, 'analista'), 38);
  assert.equal(C.vacancies(contest, 'tecnico'), 69);
  assert.equal(C.vacancies(contest, ''), 107);
  assert.equal(C.vacancies(contest, '', 'SP'), 29);
  assert.equal(C.vacancies(contest, 'analista', 'DF'), 0);
  assert.equal(C.vacancies(contest, 'analista', 'PA'), null);
  assert.equal(C.vacancies(contest, '', 'TO'), null);
});

test('day the published nominations went past the vacancies', () => {
  const r = ['2025-01-01', '2025-01-02', '2025-01-03'].map(data => rec({ data }));
  assert.equal(C.dateOver(r, 2), '2025-01-03');
  assert.equal(C.dateOver(r, 3), null);
});

test('ranking records: only rises, one per day, quota lists do not lower it', () => {
  const r = [[31, '2026-08-05'], [9, '2026-09-17'], [32, '2026-09-17'], [33, '2026-12-28'], [0, '2026-12-29']]
    .map(([classificacao, data]) => rec({ classificacao, data }));
  assert.deepEqual(C.rankingRecords(r).map(x => x.rank), [31, 32, 33]);
  assert.deepEqual(C.rankingRecords([rec({ classificacao: 1 }), rec({ classificacao: 2 })]).map(x => x.rank), [2]);
});

test('position: reached, ahead, unclear and court without calls', () => {
  const many = (n, top) => Array.from({ length: n }, (_, i) => rec({ classificacao: i ? 0 : top }));
  assert.equal(C.positionStatus(many(33, 33), 20).status, 'reached');
  const ahead = C.positionStatus(many(33, 33), 40);
  assert.deepEqual([ahead.status, ahead.missing], ['ahead', 7]);
  // 13 called, highest stated is 8th: 10th must not read as "2 to go".
  assert.equal(C.positionStatus(many(13, 8), 10).status, 'unclear');
  assert.equal(C.positionStatus(many(13, 8), 15).missing, 2);
  assert.equal(C.positionStatus([], 1).status, 'none');
});

test('since last visit: new, undone, and a fixed name is not new', () => {
  const before = [rec({ nome: 'Ana' }), rec({ nome: 'Bia' }), rec({ nome: 'Joao Errado' })];
  const seen = C.snapshot(before, '2026-12-01');
  const now = [rec({ nome: 'Ana' }), rec({ nome: 'Bia', situacao: 'sem_efeito' }),
    rec({ nome: 'João Certo', nome_publicado: 'Joao Errado' }), rec({ nome: 'Caio' })];
  const d = C.visitDiff(seen, now);
  assert.deepEqual(d.added.map(r => r.nome), ['Caio']);
  assert.deepEqual(d.undone.map(r => r.nome), ['Bia']);
  assert.deepEqual(C.visitDiff(null, now), { added: [], undone: [] });
  assert.deepEqual(C.visitDiff(C.snapshot(now, 'x'), now), { added: [], undone: [] });
});

test('validity: two years from the homologation, four when extended', () => {
  const v = C.validity(contest, 'tecnico', '2026-12-28');
  assert.deepEqual([v.end, v.left], ['2027-05-28', 151]);
  assert.equal(C.validity(contest, 'analista', '2026-12-28').end, '2027-07-02');
  const extended = structuredClone(contest);
  extended.validade.prorrogado = true;
  assert.equal(C.validity(extended, 'tecnico', '2026-12-28').end, '2029-05-28');
  assert.ok(C.validity(contest, 'tecnico', '2028-01-01').left < 0);
  assert.equal(C.addYears('2024-02-29', 1), '2025-02-28');
});

test('headline: today, one court, many courts, and a day without calls', () => {
  const t = '2026-12-28', on = (uf, data = t) => rec({ uf, data });
  const text = (...args) => C.headline(...args).text;
  assert.equal(text([on('SP'), on('SP'), on('MG')], t), 'Hoje saíram 3 convocações: 2 no TRE-SP e 1 no TRE-MG.');
  assert.equal(text([on('TSE')], t, 'tecnico'), 'Hoje saiu 1 convocação de Técnico, no TSE.');
  assert.equal(text(['SP', 'MG', 'RJ', 'BA'].map(u => on(u)), t), 'Hoje saíram 4 convocações, em 4 tribunais.');
  assert.equal(text([on('RJ', '2026-12-23')], t), 'Nenhuma convocação hoje. A última saiu há 5 dias, no TRE-RJ.');
  assert.equal(text([on('RJ', '2026-12-27'), on('SP', '2026-12-27')], t),
    'Nenhuma convocação hoje. As últimas 2 saíram ontem: 1 no TRE-RJ e 1 no TRE-SP.');
  assert.equal(text([], t), 'Nenhuma convocação até agora.');
});

test('"today" is the date in Brasilia, not in the visitor time zone', () => {
  assert.equal(C.isoInBrasilia(new Date('2026-12-28T02:30:00Z')), '2026-12-27');
  assert.equal(C.isoInBrasilia(new Date('2026-12-28T03:30:00Z')), '2026-12-28');
});

test('list filter: accents, old spelling, month, undone', () => {
  const r = [rec({ nome: 'José Ávila' }), rec({ nome: 'Certo', nome_publicado: 'Érrado' }),
    rec({ nome: 'Desfeita', situacao: 'sem_efeito' }), rec({ nome: 'Tec', cargo: TEC, uf: 'RJ', data: '2026-01-02' })];
  assert.equal(C.filterList(r, { q: 'jose avila' }).length, 1);
  assert.equal(C.filterList(r, { q: 'errado' })[0].nome, 'Certo');
  assert.equal(C.filterList(r, {}).length, 3);
  assert.equal(C.filterList(r, { undone: true }).length, 4);
  assert.equal(C.filterList(r, { job: 'tecnico', month: '2026-01', uf: 'RJ' }).length, 1);
});

test('sort by classification leaves the blanks last in both directions', () => {
  const r = [0, 5, 2].map(classificacao => rec({ classificacao }));
  assert.deepEqual(C.sortList(r, 'classificacao', 1).map(x => x.classificacao), [2, 5, 0]);
  assert.deepEqual(C.sortList(r, 'classificacao', -1).map(x => x.classificacao), [5, 2, 0]);
});

test('text from the gazette is escaped and only https links pass', () => {
  assert.equal(String(C.h`<b title="${'"x"'}">${'<img onerror=1>'}</b>`),
    '<b title="&quot;x&quot;">&lt;img onerror=1&gt;</b>');
  assert.equal(String(C.h`${[C.h`<i>${'&'}</i>`, null, false, 0]}`), '<i>&amp;</i>0');
  assert.equal(C.safeUrl('javascript:alert(1)'), '');
  assert.equal(C.safeUrl('https://www.in.gov.br/x'), 'https://www.in.gov.br/x');
});

test('CSV: BOM, status, quotes and no formula from outside text', () => {
  const csv = C.toCsv([rec({ nome: 'A "B"', situacao: 'sem_efeito' }), rec({ nome: '=1+1' })]);
  assert.ok(csv.startsWith('\ufeffNome,UF'));
  assert.match(csv, /"A ""B""".*"Tornada sem efeito"/);
  assert.match(csv, /"'=1\+1"/);
});

test('routes: old #SP links, filters in the address, junk falls back', () => {
  assert.deepEqual(C.parseRoute('#SP'), { view: 'tribunal', uf: 'SP', params: {} });
  assert.deepEqual(C.parseRoute('#/lista?uf=SP&mes=2026-08'), { view: 'lista', params: { uf: 'SP', mes: '2026-08' } });
  assert.equal(C.parseRoute('#/tribunal/XX').view, 'tribunais');
  assert.equal(C.parseRoute('#/qualquer').view, 'geral');
  assert.equal(C.parseRoute('').view, 'geral');
  assert.equal(C.formatRoute('lista', { uf: 'SP', q: '' }), '#/lista?uf=SP');
  assert.equal(C.formatRoute('tribunal', {}, 'SP'), '#/tribunal/SP');
});

test('lookup tables: names every object inherits are not courts nor jobs', () => {
  // ?cargo=constructor used to pass as a job, break the page and stay saved.
  for (const key of ['constructor', 'toString', '__proto__', 'hasOwnProperty']) {
    assert.equal(C.JOBS[key], undefined, key);
    assert.equal(C.COURTS[key], undefined, key);
  }
});

test('version: every asset in index.html and the CHANGELOG agree', () => {
  const versions = [...read('index.html').matchAll(/assets\/[\w.]+\?v=([\d.]+)/g)].map(m => m[1]);
  assert.ok(versions.length >= 4, 'index.html should load at least 4 versioned assets');
  assert.equal(new Set(versions).size, 1);
  assert.equal(read('CHANGELOG.md').match(/^## \[([\d.]+)\]/m)[1], versions[0]);
});
