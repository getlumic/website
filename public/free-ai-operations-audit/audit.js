/* Free AI operations audit form (R3-2 preview). Checks the three required fields in the browser and shows a message.
   It makes no network request: nothing is stored, nothing is sent. */
(function(){
  var f = document.getElementById('audit-form');
  if (!f) return;
  var EMAIL = /^[^\s@<>()\[\],;:"]{1,64}@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$/;
  var st = f.querySelector('[data-status-text]'), book = f.querySelector('[data-status-book]');
  var ta = f.elements.hand_work, cnt = f.querySelector('[data-count]');
  var MSG = {name: 'Enter your name.', email: 'Enter a valid work email.', company: 'Enter your company name.'};

  function counter(){ cnt.textContent = String(ta.value.length); }
  ta.addEventListener('input', counter); counter();

  function setErr(id, text){
    var el = f.elements[id], m = document.getElementById('m-' + id);
    if (text) { el.setAttribute('aria-invalid', 'true'); m.textContent = text; m.classList.add('err'); }
    else { el.removeAttribute('aria-invalid'); m.textContent = ''; m.classList.remove('err'); }
  }
  function check(id){
    var v = f.elements[id].value.trim();
    var bad = id === 'email' ? !EMAIL.test(v) || v.length > 254 : !v;
    setErr(id, bad ? MSG[id] : '');
    return !bad;
  }
  ['name', 'email', 'company'].forEach(function(id){
    var el = f.elements[id];
    el.addEventListener('blur', function(){ if (el.value.trim() || el.hasAttribute('aria-invalid')) check(id); });
    el.addEventListener('input', function(){ if (el.hasAttribute('aria-invalid')) check(id); });
  });

  f.addEventListener('submit', function(e){
    e.preventDefault();
    var first = null;
    ['name', 'email', 'company'].forEach(function(id){ if (!check(id) && !first) first = id; });
    if (first) { st.textContent = 'Check the fields marked above.'; book.hidden = true; f.elements[first].focus(); return; }
    st.textContent = 'Preview only: nothing was saved or sent.';
    book.hidden = false;
  });
})();
