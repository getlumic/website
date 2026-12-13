/* Lumi by lumic (/lumi/): progressive enhancement only. No network, no cookies, no storage. */
(function () {
  var d = document, n = navigator, ua = n.userAgent || "";
  var p = (n.userAgentData && n.userAgentData.platform) || n.platform || "";
  /* Mark the visitor's own computer on its download card. Phones, tablets and unknown systems get no mark. */
  var mobile = /Android|iPhone|iPad|iPod/i.test(ua) || (n.userAgentData && n.userAgentData.mobile) || (/Mac/i.test(p) && n.maxTouchPoints > 1);
  var os = mobile ? "" : /Mac/i.test(p) || /Macintosh/i.test(ua) ? "mac" : /Win/i.test(p) || /Windows/i.test(ua) ? "windows" : "";
  var card = os && d.querySelector('[data-dl="' + os + '"]');
  if (card) {
    card.setAttribute("data-os", os);
    card.querySelector(".lm-yours").removeAttribute("aria-hidden");
  }
  /* The demo loop runs in CSS. Here: the Pause and Play button, and a pause while the stage is off screen. */
  var demo = d.getElementById("demo"), stage = demo && demo.querySelector(".lm-stage"), btn = demo && demo.querySelector(".lm-pp");
  if (!stage || !btn || !window.matchMedia) return;
  /* Reduced motion can change after load: the button shows only while the loop can run, and a pause never outlives it. */
  var mq = matchMedia("(prefers-reduced-motion: reduce)");
  function sync() {
    demo.classList.toggle("is-live", !mq.matches);
    if (mq.matches) { stage.classList.remove("is-paused"); btn.textContent = "Pause"; }
  }
  sync();
  if (mq.addEventListener) mq.addEventListener("change", sync); else if (mq.addListener) mq.addListener(sync);
  btn.addEventListener("click", function () {
    var paused = stage.classList.toggle("is-paused");
    btn.textContent = paused ? "Play" : "Pause";
  });
  if ("IntersectionObserver" in window) {
    new IntersectionObserver(function (e) { stage.classList.toggle("is-off", !e[0].isIntersecting); }).observe(stage);
  }
})();
