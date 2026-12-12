/* get-lumic.com shared script: scroll reveals, and links into closed <details>. Loaded at the end of <body> on every page. */
(function(){
  var doc = document.documentElement;
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (!reduce) doc.classList.add('js');


  /* Scroll reveals (also reveal anything already passed, so jumps never leave blanks) */
  var rv = [].slice.call(document.querySelectorAll('.rv'));
  var ticking = false;
  function check(){
    ticking = false;
    var h = window.innerHeight;
    rv = rv.filter(function(el){
      if (el.getBoundingClientRect().top < h * 0.97) { el.classList.add('in'); return false; }
      return true;
    });
  }
  if (!reduce) {
    check();
    window.addEventListener('scroll', function(){ if (!ticking) { ticking = true; requestAnimationFrame(check); } }, {passive:true});
    window.addEventListener('resize', check);
  }


  /* A link to something inside a closed <details> (for example #sources) opens it first */
  function openTarget(){
    var id = location.hash.slice(1), el = id && document.getElementById(decodeURIComponent(id));
    var d = el && el.closest && el.closest('details');
    if (d && !d.open) { d.open = true; el.scrollIntoView(); }
  }
  openTarget();
  window.addEventListener('hashchange', openTarget);
})();

/* Checklist form: one email field. Posts to /api/checklist; on success the PDF link replaces the small print. */
(function(){
  var EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  document.querySelectorAll('form.ck-form').forEach(function(f){
    var msg = f.parentNode.querySelector('[data-ck-msg]');
    f.addEventListener('submit', function(e){
      e.preventDefault();
      var email = f.email.value.trim();
      if (!EMAIL.test(email)) { f.email.setAttribute('aria-invalid', 'true'); msg.textContent = 'Enter a valid email address.'; f.email.focus(); return; }
      f.email.removeAttribute('aria-invalid');
      var btn = f.querySelector('button'); btn.disabled = true; btn.setAttribute('aria-busy', 'true'); msg.textContent = 'Sending your checklist now.';
      fetch('/api/checklist', {method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({email: email, website: f.website.value, page: f.page.value})})
        .then(function(r){ return r.json().then(function(j){ return {ok: r.ok, status: r.status, j: j}; }); })
        .then(function(x){
          btn.removeAttribute('aria-busy');
          if (!x.ok || !x.j.ok) {
            /* the Worker answers 400 for a bad address; anything else is a server problem, so do not blame the address */
            var bad = x.status === 400;
            if (bad) f.email.setAttribute('aria-invalid', 'true');
            msg.textContent = bad ? 'Enter a valid email address.' : 'That didn’t go through on lumic’s end. Try once more, or use the email link at the bottom of this page.';
            btn.disabled = false; return;
          }
          msg.innerHTML = 'Your checklist is ready: <a href="' + x.j.pdf + '" download>Download the PDF.</a>';
          var a = document.createElement('a'); a.href = x.j.pdf; a.download = ''; document.body.appendChild(a); a.click(); a.remove();
        })
        .catch(function(){ btn.removeAttribute('aria-busy'); btn.disabled = false; f.submit(); });
    });
  });
})();
