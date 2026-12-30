// Run with: node --test test_compare.js
const { test } = require('node:test');
const assert = require('node:assert');
const { readFileSync } = require('node:fs');
const c = require('./compare.js');
const read = n => JSON.parse(readFileSync(`${__dirname}/data/${n}.json`, 'utf8'));
const LAYOUTS = read('layouts').all, ROUTES = read('routes');

const flight = (facts, more) => ({ of: 30, odds: 60, steady: false, facts: { across: '3-3', middles: 1 / 3, rows: null, ...facts }, ...more });

test('middle seats are the ones off the window and the aisle', () => {
  assert.equal(c.middlesOf('2-2'), 0);
  assert.equal(c.middlesOf('3-3'), 2 / 6);
  assert.equal(c.middlesOf('2-3-2'), 1 / 7);
  assert.equal(c.middlesOf('3-4-3'), 4 / 10);
});

test('row spacing is read as a range, and beds are not row spacing', () => {
  assert.deepEqual(c.spacing('31–32'), [31, 32]);
  assert.deepEqual(c.spacing('34'), [34, 34]);
  assert.equal(c.spacing('80 (bed)'), null);
  assert.equal(c.spacing(undefined), null);
});

test('every cabin of every airline is put somewhere', () => {
  for (const y of LAYOUTS) for (const [code] of y.seats) {
    if (y.air === 'SWA' && code === 'P') continue;
    assert.ok(c.TIERS[c.tierOf(y.air, code)], `${y.id} ${code}`);
  }
});

test('narrow planes are drawn the way compare.js says they are', () => {
  for (const y of LAYOUTS) {
    const f = y.decks.length && c.acrossOf(y.type) && c.cabinFacts(y, 'back');
    if (f) assert.equal(f.across, c.acrossOf(y.type), y.id);
  }
});

test('a known 767 has beds up front with an aisle for everyone, and few middles in the back', () => {
  const y = LAYOUTS.find(l => l.id === '76K');
  const front = c.cabinFacts(y, 'front'), back = c.cabinFacts(y, 'back');
  assert.ok(front.bed && front.aisles);
  assert.equal(back.across, '2-3-2');
  assert.ok(back.middles > .1 && back.middles < .2);
});

test('an unknown version only claims what every version shares', () => {
  const all = [{ id: 'a', air: 'X', type: 'B738', seats: [['Y', 100]], decks: [], pitch: { Y: '30' } }, { id: 'b', air: 'X', type: 'B738', seats: [['Y', 120]], decks: [], pitch: { Y: '32' } }];
  const f = c.facts(all, 'X', ['B738', ''], 'back');
  assert.deepEqual([f.rows, f.across, f.seats], [[30, 32], '3-3', null]);
  assert.deepEqual(c.facts(all, 'X', ['B738', 'b'], 'back').rows, [32, 32]);
  assert.equal(c.facts(all, 'X', ['B738', ''], 'front').none, true);
  all[0].more = 1;
  assert.equal(c.facts(all, 'X', ['B738', ''], 'back').rows, null);
  assert.equal(c.facts(all, 'X', ['B738', ''], 'front').none, undefined);
});

test('a regional jet with no cabins on file still has no middle seats', () => {
  assert.equal(c.facts([], 'SKW', ['E75L', '', 20, 76], 'back').middles, 0);
});

test('odds drop with distance and rise with steadiness', () => {
  const steps = [0, 50, 75, 95], wide = [0, 25, 50, 75], cell = n => steps.map((_, i) => wide.map((_, j) => n + 10 * i + j));
  const table = [cell(40), cell(20)], row = { mix: [['A', 'a', 30]] };
  assert.equal(c.chance(row, [row], table, steps, wide, 1), 73);
  assert.equal(c.chance(row, [row], table, steps, wide, 7), 53);
  assert.equal(c.chance(row, [row, { mix: [['B', 'b', 90]] }], table, steps, wide, 1), 71);
  assert.equal(c.chance({ mix: [['A', 'a', 9]] }, [row], table, steps, wide, 1), 0);
  assert.equal(c.chance(row, [row], [[1, 2, 3, 4]], steps, wide, 1), 4);
  assert.equal(c.chance(row, [row], undefined, steps, wide, 1), 0);
});

test('more space wins, then fewer middles, and unpublished spacing comes last', () => {
  const f = x => flight(x).facts;
  assert.ok(c.better(f({ rows: [32, 32] }), f({ rows: [30, 38] }), 'back') < 0);
  assert.ok(c.better(f({ rows: [31, 32], middles: 1 / 7 }), f({ rows: [31, 31] }), 'back') < 0);
  assert.ok(c.better(f({ middles: 0 }), f({ rows: [29, 29] }), 'back') > 0);
  assert.ok(c.better(f({ bed: true }), f({ rows: [39, 39] }), 'front') < 0);
  assert.ok(c.better(f({ none: true }), f({}), 'prem') > 0);
});

test('the pick is good and likely, or says it is a long shot', () => {
  const roomy = { rows: [34, 34] }, tight = { rows: [30, 30] };
  assert.equal(c.pick([flight(roomy, { odds: 30 }), flight(tight, { odds: 80 })], 'back').row.odds, 80);
  const risky = c.pick([flight(roomy, { odds: 30 }), flight({}, { odds: 80 })], 'back');
  assert.ok(risky.risky && risky.row.odds === 30);
  assert.equal(c.pick([flight(roomy, { of: 4 })], 'back'), null);
  assert.equal(c.pick([flight({ none: true })], 'prem'), null);
  assert.ok(c.pick([flight(tight), flight(tight)], 'back').same);
});

test('an inch either way is a tie, but fewer middle seats is not', () => {
  assert.ok(c.alike([flight({ rows: [30, 31] }), flight({ rows: [31, 32] }), flight({})], 'back'));
  assert.ok(!c.alike([flight({ rows: [29, 29] }), flight({ rows: [31, 32] })], 'back'));
  assert.ok(!c.alike([flight({}), flight({ middles: 1 / 7 })], 'back'));
});

test('a better seat that is less likely is mentioned, not picked', () => {
  const got = c.pick([flight({ rows: [34, 34] }, { odds: 30 }), flight({ rows: [30, 30] }, { odds: 80 })], 'back');
  assert.deepEqual([got.row.odds, got.gamble.odds, got.risky], [80, 30, false]);
});

test('an all-business airline has no economy', () => {
  assert.ok(c.facts([], 'DJT', ['A21N', '', 30], 'back').none);
  assert.ok(!c.facts([], 'DJT', ['A21N', '', 30], 'front').none);
});

test('planes only count as the same seats when something is known about them', () => {
  assert.equal(c.steady([{ across: '', rows: null }, { across: '', rows: null }]), false);
  assert.equal(c.steady([{ across: '3-3', rows: [31, 32] }, { across: '3-3', rows: [31, 32] }]), true);
  assert.equal(c.steady([{ across: '3-3', rows: [31, 32] }, { across: '3-3', rows: [30, 31] }]), false);
});

test('every flight in the records can be described in every cabin', () => {
  const seen = new Set();
  for (const part of [ROUTES.routes, ROUTES.abroad.routes]) for (const to of Object.values(part)) for (const l of Object.values(to)) for (const r of l)
    for (const x of r.at(-1)) seen.add(r[0] + '|' + x[0] + '|' + x[1]);
  for (const s of seen) for (const tier of Object.keys(c.TIERS)) {
    const [air, type, id] = s.split('|'), f = c.facts(LAYOUTS, air, [type, id], tier);
    assert.ok(f && (f.middles === null || f.middles >= 0 && f.middles < .5) && (!f.rows || f.rows[0] >= 28 && f.rows[1] < 60), s + tier);
  }
});
