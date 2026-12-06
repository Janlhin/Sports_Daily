(() => {
  var __getOwnPropNames = Object.getOwnPropertyNames;
  var __commonJS = (cb, mod) => function __require() {
    try {
      return mod || (0, cb[__getOwnPropNames(cb)[0]])((mod = { exports: {} }).exports, mod), mod.exports;
    } catch (e) {
      throw mod = 0, e;
    }
  };

  // src/app.ts
  var require_app = __commonJS({
    "src/app.ts"() {
      function attr(el, name) {
        return el.getAttribute(name) || "";
      }
      (function() {
        const chips = Array.from(document.querySelectorAll(".chip"));
        const subs = Array.from(document.querySelectorAll(".sb"));
        const state = { cat: "all", sub: "" };
        function apply() {
          const { cat, sub } = state;
          document.querySelectorAll(".ev").forEach((el) => {
            const okCat = cat === "all" || attr(el, "data-cat") === cat;
            const okSub = !sub || attr(el, "data-sub") === sub;
            el.classList.toggle("hide", !(okCat && okSub));
          });
          subs.forEach((b) => {
            b.classList.toggle("on", attr(b, "data-sub") === sub && attr(b, "data-cat") === cat);
          });
          chips.forEach((c) => c.classList.toggle("on", attr(c, "data-f") === cat));
          document.querySelectorAll(".grid").forEach((grid) => {
            const rows = Array.from(grid.children);
            rows.forEach((row, i) => {
              if (!row.classList.contains("catrow")) return;
              let n = 0;
              for (let j = i + 1; j < rows.length; j++) {
                const r = rows[j];
                if (r.classList.contains("catrow")) break;
                if (r.classList.contains("subrow")) {
                  let m = 0;
                  for (let k = j + 1; k < rows.length; k++) {
                    const q = rows[k];
                    if (q.classList.contains("subrow") || q.classList.contains("catrow")) break;
                    if (q.classList.contains("ev") && !q.classList.contains("hide")) m++;
                  }
                  r.classList.toggle("hide", m === 0);
                  n += m;
                }
              }
              row.classList.toggle("hide", n === 0);
            });
          });
          document.querySelectorAll(".group").forEach((g) => {
            g.classList.toggle("hide", g.querySelectorAll(".ev:not(.hide)").length === 0);
          });
          document.querySelectorAll(".day").forEach((d) => {
            const vis = d.querySelectorAll(".ev:not(.hide)").length;
            d.classList.toggle("hide", vis === 0);
            const cnt = d.querySelector(".dayhead .cnt");
            if (cnt) cnt.textContent = `${vis} \u573A`;
          });
        }
        chips.forEach((c) => {
          c.addEventListener("click", () => {
            state.cat = attr(c, "data-f");
            state.sub = "";
            apply();
          });
        });
        subs.forEach((b) => {
          b.addEventListener("click", () => {
            const s = attr(b, "data-sub");
            if (state.sub === s && state.cat === attr(b, "data-cat")) {
              state.sub = "";
            } else {
              state.cat = attr(b, "data-cat");
              state.sub = s;
            }
            apply();
          });
        });
        const zn = Array.from(document.querySelectorAll(".zn"));
        const zsecs = Array.from(document.querySelectorAll(".day[data-z]"));
        function zoneSync() {
          const y = window.scrollY + 130;
          let cur = 0;
          zsecs.forEach((s, i) => {
            if (s.offsetTop <= y) cur = i;
          });
          const active = zsecs[cur] ? attr(zsecs[cur], "data-z") : "";
          zn.forEach((a) => a.classList.toggle("on", attr(a, "data-z") === active));
        }
        window.addEventListener("scroll", zoneSync, { passive: true });
        zoneSync();
        const tvt = Array.from(document.querySelectorAll(".tvt"));
        tvt.forEach((b) => {
          b.addEventListener("click", () => {
            const d = attr(b, "data-d");
            tvt.forEach((x) => x.classList.toggle("on", x === b));
            document.querySelectorAll(".tvday").forEach((p) => {
              p.classList.toggle("hide", attr(p, "data-d") !== d);
            });
          });
        });
        document.querySelectorAll(".tvlist").forEach((list) => {
          const now = list.querySelector(".tvrow.now");
          if (now) list.scrollTop = Math.max(0, now.offsetTop - 90);
        });
      })();
    }
  });
  require_app();
})();
