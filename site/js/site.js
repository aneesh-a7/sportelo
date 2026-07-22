// Shared chrome behavior: one-shot reveal on load, respecting reduced-motion.
// No scroll listeners, no per-card hover JS -- everything else is pure CSS.
(function () {
  var prefersReduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  var revealables = document.querySelectorAll("[data-reveal]");
  revealables.forEach(function (el, i) {
    el.style.setProperty("--i", i);
    el.classList.add("reveal");
  });

  if (!prefersReduced && "IntersectionObserver" in window) {
    var io = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-in");
            io.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.1 }
    );
    document.querySelectorAll("[data-reveal-scroll]").forEach(function (el) {
      io.observe(el);
    });
  } else {
    document.querySelectorAll("[data-reveal-scroll]").forEach(function (el) {
      el.classList.add("is-in");
    });
  }
})();
