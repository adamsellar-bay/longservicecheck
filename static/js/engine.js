/* LongServiceCheck engine: long service leave owed when employment ends, by state.
   Mirrors scripts/engine.py exactly; tests/parity.test.js checks regulator examples and JS/Python parity. */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.LSLEngine = factory();
})(this, function () {
  'use strict';
  var DAY = 86400000;

  function parse(iso) {
    var p = String(iso || '').split('-');
    if (p.length !== 3) return null;
    var d = Date.UTC(+p[0], +p[1] - 1, +p[2]);
    return isNaN(d) ? null : d;
  }
  function iso(t) { return new Date(t).toISOString().slice(0, 10); }
  function addDays(isoDate, n) { return iso(parse(isoDate) + n * DAY); }
  // Anniversary n years after t; 29 Feb falls back to 28 Feb.
  function anniversary(t, n) {
    var d = new Date(t), y = d.getUTCFullYear() + n, m = d.getUTCMonth(), day = d.getUTCDate();
    var last = new Date(Date.UTC(y, m + 1, 0)).getUTCDate();
    return Date.UTC(y, m, Math.min(day, last));
  }
  function r4(x) { return Math.round(x * 10000) / 10000; }
  function r2(x) { return Math.round(x * 100) / 100; }

  // Service from first day to last day inclusive, with unpaid leave that doesn't count pushed onto the start.
  function service(start, last, unpaidWeeks) {
    var s = parse(start), l = parse(last);
    if (s === null || l === null) return null;
    var unpaid = Math.max(0, Math.round((+unpaidWeeks || 0) * 7));
    var from = s + unpaid * DAY, end = l + DAY;
    if (end <= from) return { years: 0, completed: 0, days: 0 };
    var c = 0;
    while (anniversary(from, c + 1) <= end) c++;
    var a = anniversary(from, c), b = anniversary(from, c + 1);
    return { years: c + (end - a) / (b - a), completed: c, days: Math.round((end - from) / DAY) };
  }

  function accrue(st, sv) {
    var m = st.calc.method;
    if (m === 'per60') return sv.days / 7 / 60;
    if (m === 'completed') return sv.completed * st.calc.rate;
    return sv.years * st.calc.rate;
  }
  function blocks(st, sv) {
    var b = st.blocks;
    if (!b || sv.completed < b.first_years) return 0;
    return b.first_weeks + Math.floor((sv.completed - b.first_years) / b.every_years) * b.every_weeks;
  }
  function anyFrom(st) {
    for (var i = 0; i < st.payout.length; i++) if (st.payout[i].reasons === 'any') return st.payout[i].from;
    return null;
  }

  /* inp: {start, last, unpaid_weeks, reason, taken_weeks, weekly_pay, paid}
     returns {status: missing|bad_dates|too_short|not_payable|owed, ...} */
  function check(st, inp) {
    if (!st || !inp.start || !inp.last || !inp.reason) return { status: 'missing' };
    var s = parse(inp.start), l = parse(inp.last);
    if (s === null || l === null || l < s) return { status: 'bad_dates' };
    var sv = service(inp.start, inp.last, inp.unpaid_weeks);
    var y = sv.years, out = { years: r4(y), completed: sv.completed, days: sv.days, first: st.payout[0].from, any_from: anyFrom(st) };
    if (y < st.payout[0].from) { out.status = 'too_short'; return out; }
    var rule = null;
    for (var i = 0; i < st.payout.length; i++) {
      var p = st.payout[i];
      if (y >= p.from && (p.to === null || y < p.to)) rule = p;
    }
    var reasons = rule.reasons, ok = reasons === 'any' || reasons.indexOf(inp.reason) >= 0;
    var maybe = !ok && (rule.maybe || []).indexOf(inp.reason) >= 0;
    var gross = 0, possible = null, check = !!rule.check;
    if (ok || maybe) gross = accrue(st, sv);
    else if (rule.else_method === 'blocks' && y >= rule.else_from) {
      gross = blocks(st, sv);
      if (rule.else_check) { check = true; possible = accrue(st, sv); }
    } else { out.status = 'not_payable'; out.rule_to = rule.to; return out; }
    var taken = Math.max(0, +inp.taken_weeks || 0);
    var weeks = Math.max(0, gross - taken);
    out.status = 'owed';
    out.maybe = maybe;
    out.check = check;
    out.partial = !ok && !maybe;
    out.gross = r4(gross);
    out.weeks = r4(weeks);
    if (possible !== null) out.possible = r4(Math.max(0, possible - taken));
    var pay = +inp.weekly_pay || 0;
    if (pay > 0) {
      out.amount = r2(weeks * pay);
      if (possible !== null) out.possible_amount = r2(out.possible * pay);
      if (inp.paid !== undefined && inp.paid !== null && inp.paid !== '' && !isNaN(+inp.paid)) {
        out.paid = r2(+inp.paid);
        out.shortfall = r2(out.amount - out.paid);
      }
    }
    return out;
  }

  return { check: check, service: service, addDays: addDays, parse: parse };
});
