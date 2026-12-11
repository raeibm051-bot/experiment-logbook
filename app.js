/* Experiment Logbook - small front-end helpers. The server validates everything again, so this is for convenience only. */
(function () {
  "use strict";
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };

  /* show / hide password */
  function wirePasswordWidgets() {
    $$("[data-toggle-pw]").forEach(function (b) {
      b.addEventListener("click", function () {
        var i = document.getElementById(b.dataset.togglePw);
        i.type = i.type === "password" ? "text" : "password"; b.textContent = i.type === "password" ? "Show" : "Hide";
      });
    });
    $$("[data-strength]").forEach(function (inp) {
      var bar = document.getElementById(inp.dataset.strength);
      function score(v) { var s = 0; if (v.length >= 8) s++; if (/[a-z]/.test(v) && /[A-Z]/.test(v)) s++; if (/\d/.test(v)) s++; if (/[^A-Za-z0-9]/.test(v)) s++; return s; }
      inp.addEventListener("input", function () {
        var s = score(inp.value), cols = ["#b3322d", "#b3322d", "#c77d0a", "#2a8a57", "#23764a"];
        bar.firstElementChild.style.width = (inp.value ? (s + 1) * 20 : 0) + "%"; bar.firstElementChild.style.background = cols[s];
      });
    });
  }

  /* quick form checks before the page is sent. The server repeats them */
  function wireForms() {
    $$("form[data-validate]").forEach(function (f) {
      f.addEventListener("submit", function (e) {
        var ok = true;
        $$("input,select,textarea", f).forEach(function (i) {
          if (i.closest("[hidden]") || i.disabled || i.type === "hidden") return;
          var msg = "", v = (i.value || "").trim();
          if (i.hasAttribute("required") && !v) msg = "This field is required.";
          else if (i.type === "email" && v && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v)) msg = "Enter a valid e-mail address.";
          else if (i.minLength > 0 && v && v.length < i.minLength) msg = "Use at least " + i.minLength + " characters.";
          else if (i.dataset.match && v !== document.getElementById(i.dataset.match).value) msg = "The two passwords do not match.";
          else if (i.type === "number" && v && i.max && parseFloat(v) > parseFloat(i.max)) msg = "The maximum is " + i.max + ".";
          else if (i.type === "number" && v && i.min && parseFloat(v) < parseFloat(i.min)) msg = "The minimum is " + i.min + ".";
          var err = i.parentElement.querySelector(".err") || (i.parentElement.parentElement && i.parentElement.parentElement.querySelector(".err"));
          if (err) { err.textContent = msg; err.style.display = msg ? "block" : "none"; }
          i.classList.toggle("invalid", !!msg); if (msg) ok = false;
        });
        if (!ok) e.preventDefault();
      });
    });
  }

  /* sign-up: student / instructor switch */
  function initSignup() {
    var seg = $$(".seg button[data-role]"); if (!seg.length) return;
    seg.forEach(function (b) {
      b.addEventListener("click", function () {
        seg.forEach(function (x) { x.classList.remove("on"); }); b.classList.add("on");
        var st = b.dataset.role === "Student";
        $("#role").value = b.dataset.role; $("#student-fields").hidden = !st; $("#instructor-fields").hidden = st;
      });
    });
  }

  /* assign page: live preview of the chosen experiment */
  function initAssign() {
    var sel = $("#asg-exp"); if (!sel || !window.PAGE || !PAGE.exp) return;
    function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
    function show() {
      var e = PAGE.exp[sel.value]; if (!e) return;
      $("#pv-title").textContent = e.title; $("#pv-field").textContent = e.field; $("#pv-level").textContent = e.level; $("#pv-desc").textContent = e.desc;
      $("#pv-equip").innerHTML = e.equip.length ? e.equip.map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("") : "<li>None listed</li>";
    }
    sel.addEventListener("change", show); show();
  }

  /* dot chart: values come from the data-dots attribute */
  function draw(svg, v) {
    var W = 420, H = 150, pad = 28, n = v.length;
    if (!n) { svg.innerHTML = ""; return; }
    var mean = v.reduce(function (a, b) { return a + b; }, 0) / n;
    var min = Math.min.apply(null, v), max = Math.max.apply(null, v); if (max === min) { max += 1; min -= 1; }
    var span = max - min; min -= span * .25; max += span * .25;
    function X(i) { return pad + (n === 1 ? (W - 2 * pad) / 2 : i * (W - 2 * pad) / (n - 1)); }
    function Y(y) { return H - pad - (y - min) / (max - min) * (H - 2 * pad); }
    var s = '<line x1="' + pad + '" y1="' + Y(mean) + '" x2="' + (W - pad) + '" y2="' + Y(mean) + '" stroke="#0d7a85" stroke-dasharray="5 4" stroke-width="1.5"/>';
    s += '<text x="' + pad + '" y="' + (Y(mean) - 7) + '" font-size="11" fill="#0d7a85">mean</text>';
    v.forEach(function (y, i) {
      s += '<line x1="' + X(i) + '" y1="' + Y(mean) + '" x2="' + X(i) + '" y2="' + Y(y) + '" stroke="#b9c9cc" stroke-width="1.5"/>';
      s += '<circle cx="' + X(i) + '" cy="' + Y(y) + '" r="5" fill="#16233a"/><text x="' + X(i) + '" y="' + (H - 8) + '" text-anchor="middle" font-size="11" fill="#667087">T' + (i + 1) + '</text>';
    });
    svg.innerHTML = s;
  }
  function initDots() {
    $$("svg[data-dots]").forEach(function (svg) { try { draw(svg, JSON.parse(svg.dataset.dots)); } catch (e) {} });
  }

  /* record page: live mean and standard error from the table */
  function initRecord() {
    var tb = $("#trials tbody"); if (!tb || !$("#stat-n")) return;
    var v = $$("tr[data-v]", tb).map(function (tr) { return parseFloat(tr.dataset.v); });
    var n = v.length, mean = n ? v.reduce(function (a, b) { return a + b; }, 0) / n : NaN;
    var sd = n > 1 ? Math.sqrt(v.reduce(function (a, b) { return a + (b - mean) * (b - mean); }, 0) / (n - 1)) : NaN, se = sd / Math.sqrt(n);
    function fmt(x) { if (!isFinite(x)) return "-"; var d = Math.abs(x) >= 100 ? 2 : Math.abs(x) >= 10 ? 3 : 4; return x.toFixed(d); }
    var unit = $$("tr[data-v] td:nth-child(4)", tb)[0];
    $("#stat-n").textContent = n; $("#stat-mean").textContent = fmt(mean); $("#stat-se").textContent = n > 1 ? fmt(se) : "-";
    $("#stat-result").textContent = n > 1 ? fmt(mean) + " ± " + fmt(se) + " " + (unit ? unit.textContent : "") : "Add at least 2 trials";
    var h = $("#submit-hint"), b = $("#btn-submit");
    if (h && b) h.textContent = n >= 3 ? "Your mean and standard error are saved automatically when you submit." : "Record at least 3 trials to submit your report (" + n + " so far).";
  }

  /* grade page */
  function initGrade() {
    var g = $("#grade"); if (!g) return;
    var max = parseFloat(g.dataset.max);
    function upd() { var v = parseFloat(g.value); $("#grade-pct").textContent = isFinite(v) ? (v / max * 100).toFixed(1) + "%" : "-"; g.classList.toggle("invalid", isFinite(v) && (v < 0 || v > max)); }
    g.addEventListener("input", upd); upd();
    $$("[data-fb]").forEach(function (c) { c.addEventListener("click", function () { var t = $("#feedback"); t.value = (t.value ? t.value.trim() + " " : "") + c.dataset.fb; }); });
  }

  /* fade the success message after a few seconds */
  function initFlash() {
    $$(".flash.ok").forEach(function (f) { if (f.textContent.indexOf("Temporary password") === -1) setTimeout(function () { f.style.transition = "opacity .5s"; f.style.opacity = "0"; setTimeout(function () { f.remove(); }, 600); }, 6000); });
  }

  document.addEventListener("DOMContentLoaded", function () {
    wirePasswordWidgets(); wireForms(); initSignup(); initAssign(); initDots(); initRecord(); initGrade(); initFlash();
  });
})();
