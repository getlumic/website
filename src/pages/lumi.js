/* Lumi by lumic (/lumi/): progressive enhancement only. No network, no cookies, no storage. */
(function () {
  /* Which download card is the visitor's own: "mac", "windows", or null for a phone or anything else (no mark). */
  function deskKind() {
    var hinted = navigator.userAgentData && navigator.userAgentData.platform;
    if (hinted) return hinted === "macOS" ? "mac" : hinted === "Windows" ? "windows" : null;
    var agent = navigator.userAgent || "";
    if (/Mobi|Android|iPhone|iPod/.test(agent)) return null;
    return /Macintosh|Mac OS X/.test(agent) ? "mac" : /Windows/.test(agent) ? "windows" : null;
  }
  var kind = deskKind(), own = kind && document.querySelector('[data-dl="' + kind + '"]');
  if (own) {
    own.setAttribute("data-os", kind);
    own.querySelector(".lb-yours").removeAttribute("aria-hidden");
  }

  /* The demo loop runs in CSS. Here: the Pause and Play button, which stops everything that moves on the page, and a rest while the stage is off screen. */
  var figure = document.getElementById("demo");
  var page = document.getElementById("main"), stage = figure && figure.querySelector(".lb-stage"), toggle = figure && figure.querySelector(".lb-pp");
  if (!page || !stage || !toggle || !window.matchMedia) return;
  /* Reduced motion can change after load: the button shows only while the loop can run, and a pause never outlives it. */
  var calm = matchMedia("(prefers-reduced-motion: reduce)");
  function follow() {
    figure.classList.toggle("lb-live", !calm.matches);
    if (calm.matches) { page.classList.remove("lb-paused"); toggle.textContent = "Pause"; }
  }
  follow();
  if (calm.addEventListener) calm.addEventListener("change", follow); else if (calm.addListener) calm.addListener(follow);
  toggle.addEventListener("click", function () {
    toggle.textContent = page.classList.toggle("lb-paused") ? "Play" : "Pause";
  });
  if ("IntersectionObserver" in window) {
    new IntersectionObserver(function (seen) { stage.classList.toggle("lb-off", !seen[0].isIntersecting); }).observe(stage);
  }
})();
