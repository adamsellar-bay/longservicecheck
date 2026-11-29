/* LongServiceCheck: form + result. Rules come from the inline JSON in #lsl-rules; maths from engine.js.
   Nothing typed here leaves the browser. */
(function () {
  'use strict';
  var form = document.getElementById('lsl-form');
  if (!form) return;
  var RULES = JSON.parse(document.getElementById('lsl-rules').textContent);
  var S = {}; RULES.states.forEach(function (s) { S[s.code] = s; });
  var R = {}; RULES.reasons.forEach(function (r) { R[r.code] = r.label; });
  var out = document.getElementById('lsl-result');
  var $ = function (n) { return form.elements[n]; };

  function esc(t) { return String(t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function wk(x) { var v = Math.round(x * 100) / 100; return v.toFixed(2).replace(/\.00$/, '').replace(/(\.\d)0$/, '$1') + (v === 1 ? ' week' : ' weeks'); }
  function money(x) { return '$' + x.toLocaleString('en-AU', { minimumFractionDigits: 2, maximumFractionDigits: 2 }); }
  function yrs(r) { var y = Math.floor(r.years), m = Math.floor((r.years - y) * 12 + 1e-9); return y + (y === 1 ? ' year' : ' years') + (m ? ', ' + m + (m === 1 ? ' month' : ' months') : ''); }
  function fdate(iso) { var p = iso.split('-'); return new Date(Date.UTC(+p[0], +p[1] - 1, +p[2])).toLocaleDateString('en-AU', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' }); }
  function list(items) { return '<ul>' + items.map(function (i) { return '<li>' + i + '</li>'; }).join('') + '</ul>'; }

  function letter(st, inp, r) {
    var due = LSLEngine.addDays(new Date().toISOString().slice(0, 10), 14);
    var lines = ['Subject: Long service leave payment', '', 'Hi,', '',
      'I worked for you from ' + fdate(inp.start) + ' to ' + fdate(inp.last) + '. Under the ' + st.act + ', I believe I\'m owed ' + wk(r.weeks) + ' of long service leave now that my employment has ended' +
      (r.amount !== undefined ? ', which at my ordinary pay of ' + money(+inp.weekly_pay) + ' a week is ' + money(r.amount) + '.' : '.')];
    if (r.paid !== undefined) lines.push('', 'I was paid ' + money(r.paid) + ' for long service leave' + (r.shortfall > 0 ? ', which is ' + money(r.shortfall) + ' less.' : '.'));
    lines.push('', 'Please send me the calculation you used, including my service dates, any periods you didn\'t count, and the weekly rate you applied, by ' + fdate(due) + '.',
      '', 'If we can\'t sort this out, I\'ll contact ' + st.regulator.name + '.', '', 'Thanks,', '[Your name]');
    return lines.join('\n');
  }

  function render() {
    var code = $('state').value, st = S[code];
    var inp = { start: $('start').value, last: $('last').value, reason: $('reason').value, unpaid_weeks: $('unpaid').value,
                taken_weeks: $('taken').value, weekly_pay: $('pay').value, paid: $('paid').value };
    if (!st || !inp.start || !inp.last || !inp.reason) {
      out.innerHTML = '<h2>Your result</h2><p class="muted">Choose your state, your first and last days, and why your job ended. The result appears here.</p>';
      return;
    }
    var r = LSLEngine.check(st, inp), h = '', note = st.reason_notes[inp.reason];
    if (r.status === 'bad_dates') {
      out.innerHTML = '<div class="verdict mid"><h2>Check the dates</h2><p>Your last day needs to be after your first day.</p></div>';
      return;
    }
    var srv = '<p class="facts"><b>Service counted:</b> ' + yrs(r) + (+inp.unpaid_weeks ? ' (after taking out ' + esc(inp.unpaid_weeks) + ' weeks of unpaid leave)' : '') + '</p>';
    if (r.status === 'too_short') {
      h = '<div class="verdict bad"><h2>Not enough service yet</h2><p>In ' + st.short + ', nothing is payable with under ' + r.first + ' years of continuous service.</p></div>' + srv +
        '<p>If your employer counted your service differently, or you think a break shouldn\'t have reset it, check the service rules below.</p>';
    } else if (r.status === 'not_payable') {
      h = '<div class="verdict bad"><h2>Probably not payable for this reason</h2><p>With ' + yrs(r) + ' in ' + st.short + ', long service leave is only paid out for certain reasons, and the reason you chose isn\'t one of them.</p></div>' + srv +
        (r.any_from ? '<p>From ' + r.any_from + ' years it\'s paid out however your job ends.</p>' : '') +
        (note ? '<p>' + esc(note) + '</p>' : '') +
        '<p>If your real reason was illness, incapacity or a pressing family situation, choose that option: it often qualifies.</p>';
    } else {
      var cls = r.maybe || r.check ? 'mid' : 'good';
      var head = r.maybe ? 'You may be owed ' + wk(r.weeks) : (r.partial && !r.check ? 'You\'re owed ' + wk(r.weeks) : 'You\'re owed about ' + wk(r.weeks));
      h = '<div class="verdict ' + cls + '"><h2>' + head + '</h2>' +
        (r.amount !== undefined ? '<p class="big">' + money(r.amount) + '</p><p>at ' + money(+inp.weekly_pay) + ' a week</p>' : '<p>Add your weekly pay to see it in dollars.</p>') + '</div>' + srv;
      if (r.check && r.possible !== undefined) h += '<p><b>Amount to check:</b> up to ' + wk(r.possible) + (r.possible_amount !== undefined ? ' (' + money(r.possible_amount) + ')' : '') + '. ' + esc(st.check_note) + '</p>';
      else if (r.check && st.check_note) h += '<p>' + esc(st.check_note) + '</p>';
      if (r.partial && !r.check) h += '<p>Because of why your job ended, only your untaken full entitlement is payable, not pro rata for the time since.</p>';
      if (r.maybe && note) h += '<p>' + esc(note) + '</p>';
      else if (note) h += '<p>' + esc(note) + '</p>';
      if (r.paid !== undefined) {
        if (r.shortfall > 1) h += '<div class="verdict bad"><p><b>You were paid ' + money(r.shortfall) + ' less than this.</b> Ask your employer for their calculation before assuming they\'re wrong: the checks below are where differences usually come from.</p></div>';
        else if (r.shortfall < -1) h += '<p>You were paid ' + money(-r.shortfall) + ' more than this estimate. Your employer may have used a higher averaged rate or counted extra service.</p>';
        else h += '<p>What you were paid matches this estimate.</p>';
      }
      h += '<h3>Check these before you ask</h3>' + list([
        'Were any periods left out of your service? ' + esc(st.service[0]),
        'Was the right weekly rate used? ' + esc(st.pay[0]),
        +inp.taken_weeks ? 'Leave you\'ve already taken (' + esc(inp.taken_weeks) + ' weeks) has been taken off.' : 'Have you taken any long service leave before? Add it above so it\'s taken off.',
        'Does an award, enterprise agreement or portable scheme set your leave instead? If so, its rules apply.'
      ]);
      h += '<details class="letter"><summary>Letter to your employer</summary><textarea readonly rows="14">' + esc(letter(st, inp, r)) + '</textarea><button type="button" class="btn" id="copy-letter">Copy letter</button></details>';
    }
    h += '<p class="muted small">' + esc(st.regulator.how) + ' <a href="/' + st.code + '/">' + st.short + ' rules in full</a></p>';
    out.innerHTML = h;
    var b = document.getElementById('copy-letter');
    if (b) b.addEventListener('click', function () {
      var t = out.querySelector('textarea');
      (navigator.clipboard ? navigator.clipboard.writeText(t.value) : Promise.reject()).then(function () { b.textContent = 'Copied'; }, function () { t.select(); document.execCommand('copy'); b.textContent = 'Copied'; });
    });
  }
  form.addEventListener('input', render);
  form.addEventListener('change', render);
  form.addEventListener('submit', function (e) { e.preventDefault(); render(); out.scrollIntoView({ behavior: 'smooth', block: 'start' }); });
  render();
})();
