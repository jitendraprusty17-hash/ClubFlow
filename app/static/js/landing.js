(function () {
  "use strict";

  const hamburger = document.getElementById("cf-land-hamburger");
  const drawer = document.getElementById("cf-land-drawer");
  if (hamburger && drawer) {
    hamburger.addEventListener("click", function () {
      const open = drawer.classList.toggle("is-open");
      hamburger.setAttribute("aria-expanded", String(open));
    });
    drawer.querySelectorAll("a").forEach(function (link) {
      link.addEventListener("click", function () {
        drawer.classList.remove("is-open");
        hamburger.setAttribute("aria-expanded", "false");
      });
    });
  }

  const navPill = document.getElementById("cf-nav-pill");
  if (navPill) {
    const onScroll = function () {
      navPill.classList.toggle("is-scrolled", window.scrollY > 24);
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
  }
})();
