/*
  Home page motion for hwpkit.ebenworks.co.

  The hero image is the final file, rendered. While the fill plays, white covers hide each
  filled value and wipe away as the matching script line runs; the unsigned signature line
  sits over the stamped one until the seal lands. Without this script, or under
  prefers-reduced-motion, the visitor sees the final file at once.

  Material's instant navigation swaps pages without a reload, so everything runs from
  document$ when it exists.
*/
(function () {
  "use strict";

  // Scroll reveals hide sections only when this script is running to show them again.
  document.documentElement.classList.add("hk-js");

  var EASE_OUT = "cubic-bezier(0.23, 1, 0.32, 1)";
  var STEP = 190; // ms between script lines

  function reduced() {
    return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  }

  function cancelAll(sheet) {
    sheet.querySelectorAll(".hk-cover, .hk-unsigned, .hk-seal").forEach(function (el) {
      el.getAnimations().forEach(function (a) { a.cancel(); });
    });
  }

  function play(sheet, code) {
    var timers = sheet._hkTimers || [];
    timers.forEach(clearTimeout);
    timers = sheet._hkTimers = [];
    cancelAll(sheet);

    var lines = Array.prototype.slice.call(code.querySelectorAll(".hk-line"));
    var list = code.querySelector(".hk-code__lines");
    var view = code.querySelector(".hk-code__view");
    // Lines wrap on narrow cards, so the scroll is measured from the lines themselves, and it
    // only ever stops at the top of a line: the view never shows half a line at its top edge.
    var top0 = lines[0].offsetTop;
    var need = Math.max(0, list.offsetHeight - view.clientHeight);
    var maxShift = 0;
    for (var k = 0; k < lines.length && need > 0; k++) {
      maxShift = lines[k].offsetTop - top0;
      if (maxShift >= need) break;
    }
    var status = code.querySelector(".hk-code__status");
    var seal = sheet.querySelector(".hk-seal");
    var unsigned = sheet.querySelector(".hk-unsigned");
    var covers = Array.prototype.slice.call(sheet.querySelectorAll(".hk-cover"));

    sheet.classList.remove("is-settled");
    sheet.classList.add("is-armed");
    lines.forEach(function (li) { li.classList.remove("is-active"); });
    list.style.transform = "translateY(0)";
    if (status) status.textContent = status.getAttribute("data-idle") || "";

    var t = 450;
    lines.forEach(function (li, i) {
      var at = t;
      timers.push(setTimeout(function () {
        lines.forEach(function (x) { x.classList.remove("is-active"); });
        li.classList.add("is-active");
        // Keep the running line third from the top.
        var shift = Math.min(lines[Math.max(0, i - 2)].offsetTop - top0, maxShift);
        list.style.transform = "translateY(" + -shift + "px)";
      }, at));

      covers.forEach(function (c) {
        if (+c.getAttribute("data-line") !== i + 1) return;
        c.animate(
          [{ clipPath: "inset(0 0 0 0)" }, { clipPath: "inset(0 0 0 100%)" }],
          { duration: 240, delay: at + 40, easing: EASE_OUT, fill: "both" }
        );
      });

      if (+(seal && seal.getAttribute("data-line")) === i + 1) {
        seal.animate(
          [
            { opacity: 0, transform: "scale(1.25)" },
            { opacity: 1, transform: "scale(1)" }
          ],
          { duration: 220, delay: at + 60, easing: EASE_OUT, fill: "both" }
        );
        // When the seal has landed, the stamped line in the base image takes over.
        timers.push(setTimeout(function () {
          sheet.classList.add("is-settled");
          sheet.classList.remove("is-armed");
          cancelAll(sheet);
        }, at + 60 + 240));
      }

      if (li.textContent.trim()) t += STEP;
    });

    timers.push(setTimeout(function () {
      lines.forEach(function (x) { x.classList.remove("is-active"); });
      if (status) status.textContent = status.getAttribute("data-done") || "";
    }, t + 200));
  }

  function settle(sheet, code) {
    (sheet._hkTimers || []).forEach(clearTimeout);
    sheet.classList.add("is-settled");
    sheet.classList.remove("is-armed");
    cancelAll(sheet);
    var status = code && code.querySelector(".hk-code__status");
    if (status) status.textContent = status.getAttribute("data-done") || "";
  }

  function initHero() {
    var sheet = document.querySelector(".hk-sheet");
    var code = document.querySelector(".hk-code");
    if (!sheet || !code) return;

    var run = code.querySelector(".hk-code__run");
    if (reduced() || !("IntersectionObserver" in window) || !Element.prototype.animate) {
      settle(sheet, code);
      if (run) run.hidden = true;
      return;
    }

    // The values are already hidden (hk-motion, set in the page head); from here this
    // script owns them, so the stylesheet's time-out that would show them is switched off.
    sheet.classList.add("is-armed");
    var seen = false;
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting && !seen) {
          seen = true;
          io.disconnect();
          play(sheet, code);
        }
      });
    }, { threshold: 0.35 });
    io.observe(sheet);

    if (run) {
      run.addEventListener("click", function () { play(sheet, code); });
    }
  }

  function initCopy() {
    document.querySelectorAll("[data-hk-copy]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var text = btn.getAttribute("data-hk-copy");
        var label = btn.textContent;
        var done = function () {
          btn.textContent = "Copied";
          setTimeout(function () { btn.textContent = label; }, 1600);
        };
        // Without clipboard access, select the command so it can be copied by hand.
        var selectIt = function () {
          var code = btn.parentElement && btn.parentElement.querySelector("code");
          if (!code) return;
          var range = document.createRange();
          range.selectNodeContents(code);
          var sel = window.getSelection();
          sel.removeAllRanges();
          sel.addRange(range);
        };
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(done, selectIt);
        } else {
          selectIt();
        }
      });
    });
  }

  function initReveal() {
    var items = document.querySelectorAll(".hk-reveal");
    if (!items.length) return;
    if (reduced() || !("IntersectionObserver" in window)) {
      items.forEach(function (el) { el.classList.add("is-visible"); });
      return;
    }
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) {
          e.target.classList.add("is-visible");
          io.unobserve(e.target);
        }
      });
    }, { rootMargin: "0px 0px -80px 0px" });
    items.forEach(function (el) { io.observe(el); });
  }

  function init() {
    document.body.classList.toggle("hk-home", !!document.querySelector(".hk-hero"));
    initHero();
    initCopy();
    initReveal();
  }

  if (window.document$ && typeof window.document$.subscribe === "function") {
    window.document$.subscribe(init);
  } else if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
