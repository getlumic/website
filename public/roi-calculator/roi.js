/* ROI calculator (R3-5). Client side only: reads the form, does arithmetic, writes the page and the address bar.
   No network calls, no cookies, no storage. Formulas are listed on the page and mirrored here. */
(function () {
  'use strict';
  var NS = 'roi-';
  // key, param, kind, required, min, max, min exclusive?, error text
  var F = [
    { id: 'hours', p: 'h', req: true, min: 0, max: 168, xmin: true, e: 'Enter more than 0 and up to 168.' },
    { id: 'people', p: 'p', req: true, min: 0, max: 1000, xmin: true, e: 'Enter more than 0 and up to 1,000.' },
    { id: 'cost', p: 'c', req: true, min: 0, max: 1000, xmin: true, e: 'Enter more than 0 and up to 1,000.' },
    { id: 'rework', p: 'r', req: false, min: 0, max: 100, e: 'Enter 0 to 100.' },
    { id: 'share', p: 'a', req: true, min: 0, max: 100, xmin: true, e: 'Enter more than 0 and up to 100.' },
    { id: 'build', p: 'b', req: false, min: 0, max: 1e9, xmin: true, e: 'Enter more than 0, or leave blank.' },
    { id: 'run', p: 'm', req: false, min: 0, max: 1e8, e: 'Enter 0 or more, or leave blank.' },
    { id: 'weeks', p: 'w', req: true, min: 0, max: 52, xmin: true, e: 'Enter more than 0 and up to 52.' }
  ];
  var EXAMPLE = { hours: '10', people: '3', cost: '45', rework: '10', share: '50', build: '20000', run: '500', weeks: '48' };
  var ICON = window.ROI_ERR_ICON || '';
  var $ = function (id) { return document.getElementById(id); };
  var form = $('roi-form');
  if (!form) return;
  var touched = {};
  var timer = 0;
  var usd = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 });
  var num0 = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 });
  var num1 = new Intl.NumberFormat('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 });

  function parse(raw) {
    var t = String(raw).replace(/[\s$,%]/g, '');
    if (t === '') return { blank: true };
    if (!/^(\d+\.?\d*|\.\d+)$/.test(t)) return { bad: true };
    return { v: parseFloat(t) };
  }
  function read() {
    var vals = {}, errs = {}, any = false;
    F.forEach(function (f) {
      var r = parse($(NS + f.id).value);
      if (r.blank) {
        if (f.req) errs[f.id] = { missing: true, msg: 'Enter a number.' };
        else vals[f.id] = 0, vals[f.id + '_blank'] = true;
        return;
      }
      any = true;
      if (r.bad || r.v > f.max || (f.xmin ? r.v <= f.min : r.v < f.min)) { errs[f.id] = { msg: f.e }; return; }
      vals[f.id] = r.v;
    });
    return { vals: vals, errs: errs };
  }
  function hrs(n) { return (Math.abs(n - Math.round(n)) < 1e-9 ? num0.format(n) : num1.format(n)) + ' hrs'; }
  function money(n) { return n < 0 ? '(' + usd.format(-n) + ')' : usd.format(n); }
  function payback(build, net) {
    if (build == null) return { cell: 'Add build cost', text: null };
    if (net <= 0) return { cell: 'No payback', text: null, none: true };
    var m = build / (net / 12);
    if (m > 120) return { cell: 'Over 10 years', text: 'more than 10 years' };
    if (m < 1) return { cell: 'Under 1 month', text: 'under 1 month' };
    var s = num1.format(m) + ' months';
    return { cell: s, text: 'about ' + num1.format(m) + ' months' };
  }
  function compute(v) {
    var manual = v.hours * v.people;
    var rework = manual * (v.rework / 100);
    var now = manual + rework;
    var savedWk = now * (v.share / 100);
    var savedYr = savedWk * v.weeks;
    var gross = savedYr * v.cost;
    var runYr = v.run * 12;
    var net = gross - runYr;
    var build = v.build_blank ? null : v.build;
    var netHalf = gross / 2 - runYr;
    return { manual: manual, rework: rework, now: now, savedWk: savedWk, savedYr: savedYr, gross: gross, runYr: runYr, net: net,
      build: build, pb: payback(build, net), netHalf: netHalf, pbHalf: payback(build, netHalf) };
  }
  function setCell(k, text) {
    var c = document.querySelector('[data-k="' + k + '"]');
    if (!c) return;
    c.textContent = text;
    if (text === 'Not yet') c.setAttribute('data-empty', ''); else c.removeAttribute('data-empty');
  }
  function sentence(o) {
    var h = '<b>' + num0.format(o.savedYr) + ' hours</b> a year';
    if (o.net <= 0) {
      return 'At these numbers, automating the work would save about ' + h + ', but running costs take all of the savings, so the build does not pay back.';
    }
    var s = 'At these numbers, automating the work would save about ' + h + ', worth about <b>' + usd.format(o.net) + '</b> a year after running costs.';
    if (o.build == null) return s + ' Add a build cost to see the payback.';
    return s + ' A build costing ' + usd.format(o.build) + ' would pay back in <b>' + o.pb.text + '</b>.';
  }
  function paint() {
    var r = read(), keys = Object.keys(r.errs);
    var shown = {};
    F.forEach(function (f) {
      var e = r.errs[f.id];
      var field = $(NS + f.id), ctl = $(NS + f.id + '-ctl'), out = $(NS + f.id + '-err');
      var show = e && (!e.missing || touched[f.id]);
      if (show) { ctl.setAttribute('data-invalid', ''); field.setAttribute('aria-invalid', 'true'); out.innerHTML = ICON + '<span></span>'; out.lastChild.textContent = e.msg; shown[f.id] = 1; }
      else { ctl.removeAttribute('data-invalid'); field.removeAttribute('aria-invalid'); out.textContent = ''; }
    });
    var sum = $('roi-sum');
    var cells = ['manual', 'rework', 'now', 'saved-wk', 'saved-yr', 'gross', 'runyr', 'net', 'buildrow', 'payback', 'net-half', 'payback-half'];
    if (keys.length) {
      cells.forEach(function (k) { setCell(k, 'Not yet'); });
      var anyBad = keys.some(function (k) { return !r.errs[k].missing; });
      sum.textContent = anyBad ? 'Fix the fields marked with an error and your estimate shows up here.' : 'Fill in the numbers above and your estimate shows up here.';
    } else {
      var o = compute(r.vals);
      setCell('manual', hrs(o.manual));
      setCell('rework', hrs(o.rework));
      setCell('now', hrs(o.now));
      setCell('saved-wk', hrs(o.savedWk));
      setCell('saved-yr', num0.format(o.savedYr) + ' hrs');
      setCell('gross', money(o.gross));
      setCell('runyr', money(o.runYr));
      setCell('net', money(o.net));
      setCell('buildrow', o.build == null ? 'Not yet' : money(o.build));
      setCell('payback', o.pb.cell);
      setCell('net-half', money(o.netHalf));
      setCell('payback-half', o.pbHalf.cell);
      sum.innerHTML = sentence(o);
    }
    writeUrl(r.errs);
  }
  function writeUrl(errs) {
    var q = [];
    F.forEach(function (f) {
      var v = $(NS + f.id).value.trim();
      if (v !== '' && !errs[f.id] && !(f.id === 'weeks' && v === '48')) q.push(f.p + '=' + encodeURIComponent(v));
    });
    try { history.replaceState(null, '', location.pathname + (q.length ? '?' + q.join('&') : '') + location.hash); } catch (e) { /* file: or sandboxed */ }
  }
  function later() { clearTimeout(timer); timer = setTimeout(paint, 250); }

  F.forEach(function (f) {
    var el = $(NS + f.id);
    el.addEventListener('input', later);
    el.addEventListener('blur', function () { touched[f.id] = true; clearTimeout(timer); paint(); });
  });
  form.addEventListener('submit', function (e) { e.preventDefault(); clearTimeout(timer); paint(); });
  $('roi-example').addEventListener('click', function () {
    F.forEach(function (f) { $(NS + f.id).value = EXAMPLE[f.id]; });
    touched = {};
    paint();
  });
  $('roi-clear').addEventListener('click', function () {
    F.forEach(function (f) { $(NS + f.id).value = f.id === 'weeks' ? '48' : ''; });
    touched = {};
    paint();
    $(NS + 'hours').focus();
  });

  // shared link: ?h=10&p=3&c=45&r=10&a=50&b=20000&m=500&w=48
  var qs = new URLSearchParams(location.search);
  F.forEach(function (f) { if (qs.has(f.p)) $(NS + f.id).value = String(qs.get(f.p)).slice(0, 14); });
  paint();
})();
