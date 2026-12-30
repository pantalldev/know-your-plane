// Compares the flights on one route by the seats you'd sit in. No page code in here, so node can test it (test_compare.js).
// live.py puts this file inside page.html.

const TIERS = { back: 'Economy', extra: 'Extra legroom', prem: 'Premium economy', front: 'First and business' };

const ALL_BUSINESS = ['DJT'];      // La Compagnie sells nothing else

// Which of those four each airline's cabin belongs to. Codes are the ones in pipeline/layouts.py.
function tierOf(air, code) {
  if (code === 'W') return 'prem';
  if (code === 'C' || code === 'X') return 'extra';
  if (code === 'P') return air === 'ANA' ? 'front' : air === 'SWA' ? null : 'extra';   // Southwest's Preferred is only nearer the front
  return 'MYS'.includes(code) ? 'back' : 'front';
}

// These bodies are too narrow for economy to be laid out any other way, whoever flies them.
const NARROW = {
  '3-3': 'A318 A319 A320 A321 A19N A20N A21N B734 B735 B736 B737 B738 B739 B37M B38M B39M B3XM B752 B753',
  '2-3': 'BCS1 BCS3 B712',
  '2-2': 'E170 E75L E75S E190 E195 E290 E295 CRJ2 CRJ7 CRJ9 CRJX DH8D AT72 AT76',
  '1-2': 'E135 E145',
};
const acrossOf = type => Object.keys(NARROW).find(k => NARROW[k].split(' ').includes(type)) || '';

// '3-3' has 2 middles in 6 seats
function middlesOf(across) {
  const groups = across.split('-').map(Number);
  const middles = groups.reduce((n, g) => n + Math.max(0, g - 2), 0);
  return middles / groups.reduce((a, b) => a + b, 0);
}

// '31–32' is [31, 32]; beds are measured differently, so they aren't row spacing
function spacing(text) {
  if (!text || /bed/.test(text)) return null;
  const n = text.match(/[\d.]+/g).map(Number);
  return [n[0], n.at(-1)];
}

// What one layout's cabin is like: seats across, share of middle seats, row spacing, and so on. null if the plane doesn't have it.
function cabinFacts(layout, tier) {
  let codes = layout.seats.map(s => s[0]).filter(c => tierOf(layout.air, c) === tier);
  if (!codes.length) return layout.seats.length || tier !== 'back' ? null : { across: acrossOf(layout.type), seats: layout.total };
  if (tier === 'front' && codes.length > 1) codes = [codes.find(c => 'DJ'.includes(c)) || codes[0]];      // business, not the few seats in First
  const code = codes[0], shapes = {};
  let all = 0, middle = 0, noAisle = 0;
  for (const [, rows] of layout.decks) for (const [, letters, zones] of rows) {
    if (!codes.some(c => zones.includes(c))) continue;
    const shape = letters.split(' ').map(g => g.replace(/\./g, '').length).filter(Boolean).join('-');
    for (let i = 0; i < letters.length; i++) {
      if (' .'.includes(letters[i]) || zones[i] !== code) continue;
      const aisle = /(^| )\.*$/.test(letters.slice(0, i)) && letters.slice(0, i).includes(' ') || /^\.* /.test(letters.slice(i + 1));
      const window = i === 0 || i === letters.length - 1;
      all++;
      if (!aisle) noAisle++;
      if (!aisle && !window) middle++;
      shapes[shape] = (shapes[shape] || 0) + 1;
    }
  }
  const pitch = layout.pitch && layout.pitch[code], extras = (layout.am || [])[layout.seats.findIndex(s => s[0] === code)];
  const across = Object.keys(shapes).sort((a, b) => shapes[b] - shapes[a])[0] || (tier === 'back' || tier === 'extra' ? acrossOf(layout.type) : '');
  return {
    code, across, seats: layout.seats.find(s => s[0] === code)[1],
    middles: all ? middle / all : across ? middlesOf(across) : null,
    rows: spacing(pitch), bed: /bed/.test(pitch || ''), aisles: all > 0 && !noAisle,
    screen: extras ? extras.includes('screen') : null,
  };
}

// The same for a plane whose version isn't known: only what every version it could be agrees on, and the widest range of spacing.
// `none` means it has no such cabin, `partly` that only some versions do.
function facts(layouts, air, [type, id], tier) {
  const versions = layouts.filter(y => y.air === air && y.type === type), known = versions.find(y => y.id === id);
  const open = !known && versions.some(y => y.more);
  const list = (known ? [known] : versions).map(y => cabinFacts(y, tier));
  if (!list.length) {
    if (ALL_BUSINESS.includes(air)) return tier === 'front' ? { across: '', middles: null, rows: null, unknown: true } : { none: true, across: '', middles: null, rows: null };
    const across = tier === 'back' ? acrossOf(type) : '';
    return across ? { across, middles: middlesOf(across), rows: null, unknown: true } : { across: '', middles: null, rows: null, unknown: true };
  }
  const has = list.filter(Boolean);
  if (!has.length) return open ? { across: '', middles: null, rows: null, unknown: true } : { none: true, across: '', middles: null, rows: null };
  const same = k => has.every(f => f[k] === has[0][k]) ? has[0][k] : null;
  const across = same('across') || (tier === 'back' ? acrossOf(type) : '');
  return {
    across, code: same('code'), seats: same('seats'), bed: !open && has.every(f => f.bed), aisles: !open && has.every(f => f.aisles), screen: open ? null : same('screen'),
    middles: across ? has.reduce((n, f) => n + (f.middles ?? middlesOf(across)), 0) / has.length : null,
    rows: !open && has.every(f => f.rows) ? [Math.min(...has.map(f => f.rows[0])), Math.max(...has.map(f => f.rows[1]))] : null,
    partly: has.length < list.length,
  };
}

// The chance, in %, that a flight still has its usual cabin this many months after the records end. It depends on how steady that
// departure was, and on how common the cabin is on the airline's whole route (`route` is all of its departures). Measured in
// pipeline/routes.py and abroad.py. 0 means there's too little to say.
function chance(row, route, table, steps, wide, gap) {
  const top = row.mix[0], total = l => l.reduce((n, x) => n + x[2], 0), step = (l, share) => l.filter(s => 100 * share + 1e-6 >= s).length - 1;
  const same = x => x[0] === top[0] && x[1] === top[1] && x[3] === top[3];
  if (!table || total(row.mix) < 10) return 0;
  const cell = table[Math.min(Math.max(gap, 1), table.length) - 1][step(steps, top[2] / total(row.mix))];
  if (!Array.isArray(cell)) return cell;
  const all = route.flatMap(r => r.mix);
  return cell[step(wide, total(all.filter(same)) / total(all))];
}

// Would every plane that turns up on this flight feel the same in this cabin? Rare ones, under 1 in 20, don't count.
function steady(list) {
  const look = f => f.none ? 'none' : !f.across && !f.rows && !f.bed ? null : [f.across, f.rows, f.bed, f.aisles].join();
  return list.every(f => look(f) !== null && look(f) === look(list[0])) && (list.length === 1 || !!list[0].rows || !!list[0].none);
}

// Better seats first. In economy: more space between rows, then fewer middle seats. Up front: a bed, then an aisle for every seat, then
// space between rows. Anything an airline doesn't publish sorts after the ones that do.
function better(a, b, tier) {
  const row = f => f.rows ? f.rows[0] : 0, middle = f => f.middles ?? 1;
  if (!!a.none !== !!b.none) return a.none ? 1 : -1;
  if (tier === 'front' && a.bed !== b.bed && (a.bed || b.bed)) return a.bed ? -1 : 1;
  if (tier === 'front' && a.aisles !== b.aisles && (a.aisles || b.aisles)) return a.aisles ? -1 : 1;
  return row(b) - row(a) || Math.round(100 * (middle(a) - middle(b)));
}

// The flight worth picking: the best seats among those more likely than not to be on the plane. If that would mean settling for one
// with nothing known about its seats, or there isn't one, it's the best seats that might be, and `risky` says so.
function pick(rows, tier) {
  const known = rows.filter(r => !r.facts.none && !r.facts.partly && (r.facts.rows || r.facts.middles !== null || r.facts.bed || r.facts.aisles) && r.of >= 10);
  if (!known.length) return null;
  const sort = l => [...l].sort((a, b) => better(a.facts, b.facts, tier) || (b.steady - a.steady) || b.odds - a.odds);
  const measured = r => r.facts.rows || r.facts.bed || r.facts.aisles, safe = known.filter(r => r.odds >= 50 || r.steady);
  const risky = !safe.length || known.some(measured) && !safe.some(measured), best = sort(risky ? known : safe)[0];
  const level = (risky ? known : safe).filter(r => !better(best.facts, r.facts, tier));
  const top = sort(known)[0];      // what you'd get by gambling, if that's better than the pick
  return { row: best, risky, ties: level.length, same: alike(rows, tier), gamble: better(top.facts, best.facts, tier) < 0 ? top : null };
}

// Too close to matter: the same share of middle seats, and an inch or less between the ones whose spacing is known
function alike(rows, tier) {
  const f = rows.map(r => r.facts), first = f.filter(x => x.rows).map(x => x.rows[0]);
  if (tier === 'front' || f.some(x => x.none || x.partly || x.middles === null)) return rows.every(r => !better(rows[0].facts, r.facts, tier));
  return Math.max(...f.map(x => x.middles)) - Math.min(...f.map(x => x.middles)) < .04 && (!first.length || Math.max(...first) - Math.min(...first) <= 1);
}

if (typeof module !== 'undefined') module.exports = { TIERS, tierOf, acrossOf, middlesOf, spacing, cabinFacts, facts, chance, steady, better, alike, pick };
