// Regulator worked examples + JS/Python parity for the long service leave engine. Run: node tests/parity.test.js
const fs = require('fs'), path = require('path'), { execFileSync } = require('child_process');
const E = require('../static/js/engine.js');
const rules = JSON.parse(fs.readFileSync(path.join(__dirname, '../rules/states.json'), 'utf8'));
const S = Object.fromEntries(rules.states.map(s => [s.code, s]));
let fails = 0, checks = 0;
function eq(label, got, want, tol) {
  checks++;
  const ok = typeof want === 'number' ? Math.abs(got - want) <= (tol || 1e-9) : got === want;
  if (!ok) { fails++; console.log(`FAIL ${label}: got ${JSON.stringify(got)}, want ${JSON.stringify(want)}`); }
}
const run = (code, inp) => E.check(S[code], inp);

// --- Worked examples published by the regulators ---
// QLD (Business Queensland): terminated after 12 years, no leave taken -> 10.4000 weeks
eq('QLD 12 years', run('qld', { start: '2014-03-03', last: '2026-03-02', reason: 'resigned' }).weeks, 10.4);
// QLD: 7 years then plain resignation -> not payable; redundancy -> payable
eq('QLD 8y resigned', run('qld', { start: '2018-01-01', last: '2025-12-31', reason: 'resigned' }).status, 'not_payable');
eq('QLD 8y redundant', run('qld', { start: '2018-01-01', last: '2025-12-31', reason: 'redundant' }).weeks, 6.9333, 1e-4);
eq('QLD 8y dismissed_other = maybe', run('qld', { start: '2018-01-01', last: '2025-12-31', reason: 'dismissed_other' }).maybe, true);
// SA (SafeWork SA): Aisha, 8.5 years -> 10.4 weeks (8 completed years x 1.3)
eq('SA 8.5 years', run('sa', { start: '2017-06-01', last: '2025-11-30', reason: 'resigned' }).weeks, 10.4);
eq('SA serious misconduct 8y', run('sa', { start: '2017-06-01', last: '2025-11-30', reason: 'dismissed_serious' }).status, 'not_payable');
eq('SA 10 years', run('sa', { start: '2015-01-01', last: '2024-12-31', reason: 'resigned' }).weeks, 13);
// VIC (1 week per 60 weeks of service): exactly 7 years = 2,557 days = 365.29 weeks -> 6.0881 weeks
eq('VIC 7 years', run('vic', { start: '2018-01-01', last: '2024-12-31', reason: 'resigned' }).weeks, 6.0881);
eq('VIC 6.9y not payable', run('vic', { start: '2019-01-01', last: '2025-11-30', reason: 'redundant' }).status, 'too_short');
eq('VIC misconduct 8y still paid', run('vic', { start: '2017-01-01', last: '2024-12-31', reason: 'dismissed_serious' }).status, 'owed');
// NSW: 20 years -> 17.33 weeks; 10 years -> 8.67
eq('NSW 20 years', run('nsw', { start: '2005-07-01', last: '2025-06-30', reason: 'resigned' }).weeks, 17.3333, 1e-4);
eq('NSW 10 years', run('nsw', { start: '2015-07-01', last: '2025-06-30', reason: 'resigned' }).weeks, 8.6667, 1e-4);
eq('NSW 6y resigned', run('nsw', { start: '2019-07-01', last: '2025-06-30', reason: 'resigned' }).status, 'not_payable');
eq('NSW 6y redundant', run('nsw', { start: '2019-07-01', last: '2025-06-30', reason: 'redundant' }).weeks, 5.2, 1e-4);
eq('NSW 4y', run('nsw', { start: '2021-07-01', last: '2025-06-30', reason: 'redundant' }).status, 'too_short');
// TAS (WorkSafe Tasmania): exactly 9 years, resigns because of ill-health -> 9/10 x 8.667
eq('TAS 9y ill-health', run('tas', { start: '2016-02-01', last: '2025-01-31', reason: 'resigned_pressing' }).weeks, 7.8, 1e-4);
eq('TAS 9y resigned', run('tas', { start: '2016-02-01', last: '2025-01-31', reason: 'resigned' }).status, 'not_payable');
const t12 = run('tas', { start: '2013-02-01', last: '2025-01-31', reason: 'resigned' });
eq('TAS 12y resigned: certain', t12.weeks, 8.6667, 1e-4);
eq('TAS 12y resigned: check', t12.check, true);
eq('TAS 12y resigned: possible', t12.possible, 10.4, 1e-4);
eq('TAS 16y resigned: certain blocks', run('tas', { start: '2009-02-01', last: '2025-01-31', reason: 'resigned' }).weeks, 13, 1e-4);
// ACT (WorkSafe ACT): 7 years -> 6.0667 weeks; 6 years only for set reasons
eq('ACT 7 years', run('act', { start: '2018-03-01', last: '2025-02-28', reason: 'resigned' }).weeks, 6.0667, 1e-4);
eq('ACT 6y resigned', run('act', { start: '2019-03-01', last: '2025-02-28', reason: 'resigned' }).status, 'not_payable');
eq('ACT 6y retired', run('act', { start: '2019-03-01', last: '2025-02-28', reason: 'retired' }).weeks, 5.2, 1e-4);
// NT: 10 years -> 13 weeks; 8.9 years redundancy -> 8 x 1.3
eq('NT 10 years', run('nt', { start: '2015-01-01', last: '2024-12-31', reason: 'resigned' }).weeks, 13);
eq('NT 8.9y redundant', run('nt', { start: '2016-02-01', last: '2024-12-31', reason: 'redundant' }).weeks, 10.4, 1e-9);
eq('NT 8y resigned', run('nt', { start: '2016-02-01', last: '2024-12-31', reason: 'resigned' }).status, 'not_payable');
// WA: 7+ years resignation paid; serious misconduct before 10 -> nothing; after 10 -> full blocks only
eq('WA 8y resigned', run('wa', { start: '2017-01-01', last: '2024-12-31', reason: 'resigned' }).weeks, 6.9333, 1e-4);
eq('WA 8y misconduct', run('wa', { start: '2017-01-01', last: '2024-12-31', reason: 'dismissed_serious' }).status, 'not_payable');
eq('WA 13y misconduct', run('wa', { start: '2012-01-01', last: '2024-12-31', reason: 'dismissed_serious' }).weeks, 8.6667, 1e-4);
// Unpaid leave pushes the milestone back; leave already taken is deducted; money maths
eq('NSW unpaid 6 weeks: under 10y', run('nsw', { start: '2015-07-01', last: '2025-06-30', unpaid_weeks: 6, reason: 'resigned' }).status, 'not_payable');
const m = run('vic', { start: '2015-01-01', last: '2024-12-31', reason: 'resigned', taken_weeks: 2, weekly_pay: 1200, paid: 5000 });
eq('VIC taken deducted', m.weeks, Math.round((m.days / 7 / 60 - 2) * 10000) / 10000);
eq('VIC amount', m.amount, Math.round((m.days / 7 / 60 - 2) * 1200 * 100) / 100);
eq('VIC shortfall', m.shortfall, Math.round((m.amount - 5000) * 100) / 100);
eq('bad dates', run('vic', { start: '2025-01-01', last: '2024-01-01', reason: 'resigned' }).status, 'bad_dates');
eq('leap day start', E.service('2016-02-29', '2025-02-27').completed, 9);

// --- Parity: JS vs Python on a grid ---
const reasons = rules.reasons.map(r => r.code), cases = [];
const starts = ['2014-02-28', '2016-02-29', '2017-06-15', '2018-09-03', '2020-01-01', '2012-11-30'];
const lasts = ['2025-11-28', '2026-02-27', '2024-06-30', '2026-12-31'];
for (const code of Object.keys(S)) for (const start of starts) for (const last of lasts) for (const reason of reasons)
  for (const extra of [{}, { unpaid_weeks: 7.5, taken_weeks: 1.25, weekly_pay: 1234.56, paid: '4000' }, { weekly_pay: 'x', taken_weeks: '' }])
    cases.push({ code, inp: Object.assign({ start, last, reason }, extra) });
const py = JSON.parse(execFileSync('python3', [path.join(__dirname, 'parity_dump.py')], { input: JSON.stringify(cases), maxBuffer: 1 << 26 }).toString());
cases.forEach((c, i) => {
  const js = run(c.code, c.inp), p = py[i];
  for (const k of new Set([...Object.keys(js), ...Object.keys(p)])) {
    const a = js[k], b = p[k];
    checks++;
    const same = (typeof a === 'number' && typeof b === 'number') ? Math.abs(a - b) < 1e-9 : a === b;
    if (!same) { fails++; if (fails < 20) console.log(`PARITY ${c.code} ${JSON.stringify(c.inp)} ${k}: js=${JSON.stringify(a)} py=${JSON.stringify(b)}`); }
  }
});
console.log(`${checks - fails}/${checks} checks passed (${cases.length} parity cases)`);
process.exit(fails ? 1 : 0);
