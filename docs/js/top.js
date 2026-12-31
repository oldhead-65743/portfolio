// トップ：写真の切り替え、波形、可変濃度の帯、動かせる枠
(function () {
  'use strict';
  var S = window.Signal, $ = function (q) { return document.querySelector(q); };
  var show = $('[data-slideshow]');
  if (!show || !S) return;
  var slides = Array.from(show.querySelectorAll('.slideshow__img')), proofs = Array.from(document.querySelectorAll('[data-proof]'));
  if (!slides.length) return;
  var seconds = Math.max(2, parseFloat(show.dataset.seconds) || 6);
  var FPS = 8, FILM = 24;                       // 波形と帯のコマ数（毎秒）
  var TILT = [2.5, -2, 4, -3, 1.5, -4, 3, -1.5];
  var i = 0, t = 0, run = true, spec = [], lum = [];
  var link = $('[data-slide-link]'), note = $('[data-note]'), log = $('[data-log]'), grain = $('[data-grain]');
  var scope = $('[data-scope]'), input = $('[data-input]'), film = $('[data-film]'), motion = $('[data-motion]');

  // ---- 表示中の作品 ----
  function analyse(k) {
    if (spec[k]) return;
    S.ready(slides[k]).then(function (img) { lum[k] = S.gray(img, 90, 60); spec[k] = S.spectrum(img); if (k === i) { wave(1); strip(0); } }).catch(function () {});
  }
  function go(k) {
    i = (k + slides.length) % slides.length;
    slides.forEach(function (e, n) { e.classList.toggle('is-active', n === i); });
    proofs.forEach(function (e, n) { e.classList.toggle('is-active', n === i); if (n === i) e.setAttribute('aria-current', 'true'); else e.removeAttribute('aria-current'); });
    var d = slides[i].dataset;
    link.href = d.href; link.setAttribute('aria-label', d.title + 'の作品ページを開く');
    var cut = d.title.indexOf(' 〜');
    $('[data-title]').textContent = cut < 0 ? d.title : d.title.slice(0, cut) + ' ';
    $('[data-sub]').textContent = cut < 0 ? '' : d.title.slice(cut + 1);
    $('[data-year]').textContent = d.year; $('[data-place]').textContent = d.place;
    note.style.transform = 'rotate(' + TILT[i % TILT.length] + 'deg)';
    slides.forEach(function (_, n) { if (n === i || n === (i + 1) % slides.length) { slides[n].loading = 'eager'; analyse(n); } });
  }

  // ---- 波形：写真の上から t の高さの横一列を、周波数に分けて描く ----
  var now = new Float32Array(S.BINS), hist = [], peak = 0;
  function fit(c) {
    var r = Math.min(2, window.devicePixelRatio || 1), w = Math.round(c.clientWidth * r), h = Math.round(c.clientHeight * r);
    if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
    var x = c.getContext('2d'); x.clearRect(0, 0, w, h); x.lineJoin = 'round'; return { x: x, w: w, h: h, r: r };
  }
  function wave(k) {
    var s = spec[i]; if (!s) return;
    var y = t * (S.ROWS - 1), a = Math.floor(y), f = y - a, b = Math.min(S.ROWS - 1, a + 1), n;
    peak = 0;
    for (n = 0; n < S.BINS; n++) {
      now[n] += (s[a * S.BINS + n] * (1 - f) + s[b * S.BINS + n] * f - now[n]) * k;
      peak = Math.max(peak, now[n]);
    }
    hist.unshift(Float32Array.from(now)); hist.length = Math.min(hist.length, 11);
    paint(a);
  }
  function paint(row) {
    var c = fit(scope), n, g;
    c.x.lineWidth = c.r; c.x.strokeStyle = 'rgba(143,176,232,0.35)'; c.x.beginPath();
    for (n = 1; n < 10; n++) { c.x.moveTo(c.w * n / 10, 0); c.x.lineTo(c.w * n / 10, c.h); }
    for (n = 1; n < 7; n++) { c.x.moveTo(0, c.h * n / 7); c.x.lineTo(c.w, c.h * n / 7); }
    c.x.stroke();
    var look = [[10, 'rgba(95,143,230,0.16)'], [8, 'rgba(95,143,230,0.26)'], [6, 'rgba(143,176,232,0.32)'], [4, 'rgba(143,176,232,0.42)'], [2, 'rgba(169,198,247,0.55)'], [0, '#fbfbf8']];
    look.forEach(function (l) {
      var p = hist[l[0]]; if (!p) return;
      c.x.strokeStyle = l[1]; c.x.lineWidth = (l[0] ? 2 : 2.5) * c.r; c.x.beginPath();
      for (n = 0; n < p.length; n++) c.x.lineTo(n / (p.length - 1) * c.w, (0.94 - p[n] * 0.86) * c.h);
      c.x.stroke();
    });
    g = lum[i]; c = fit(input); c.x.strokeStyle = '#0a3a9e'; c.x.lineWidth = 2 * c.r; c.x.beginPath();
    for (n = 0; n < 90; n++) c.x.lineTo(n / 89 * c.w, (0.94 - g[row * 90 + n] * 0.88) * c.h);
    c.x.stroke();
    log.textContent = 'slide ' + (i + 1) + '/' + slides.length + '  ' + slides[i].dataset.slug +
      '\nrow   ' + String(row + 1).padStart(2, '0') + '/' + S.ROWS + '  peak ' + peak.toFixed(2) + '\nwave  ' + FPS + ' fps';
  }

  // ---- 可変濃度の帯：波の高さではなく縞の濃さで表し、右から左へ送る ----
  var buf = [], sx = 0, col = 90, line = 0, mean = 0.5, dev = 0.05;
  function next() {
    if (col >= 90) { col = 0; line = Math.min(59, Math.floor(t * 60)); }
    var q = lum[i][line * 90 + col++] - mean;
    mean += q * 0.22; dev += (Math.abs(q) - dev) * 0.06;      // 平らな場所でも縞が出るよう感度を合わせる
    return Math.max(0.03, Math.min(1, 0.5 - q / (dev * 3.2 + 0.006)));
  }
  function strip(dt) {
    if (!lum[i]) return;
    var bar = 6, n = Math.ceil(film.width / bar) + 1, x = film.getContext('2d'), k;
    while (buf.length < n) buf.push(next());
    for (sx += dt * 130; sx >= bar; sx -= bar) { buf.shift(); buf.push(next()); }
    for (k = 0; k < n; k++) { x.fillStyle = S.ink(buf[k]); x.fillRect(Math.round(k * bar - sx), 0, bar + 1, film.height); }
  }

  // ---- 動き ----
  var last = 0, w1 = 0, w2 = 0;
  function loop(n) {
    var dt = Math.min(0.1, (n - (last || n)) / 1000); last = n;
    if (run) {
      t += dt / seconds;
      if (t >= 1) { t = 0; go(i + 1); }
      if ((w1 += dt) >= 1 / FPS) { w1 = 0; wave(0.75); grain.style.backgroundPosition = Math.floor(Math.random() * 384) + 'px ' + Math.floor(Math.random() * 384) + 'px'; }
      if ((w2 += dt) >= 1 / FILM) { strip(w2); w2 = 0; }
    }
    requestAnimationFrame(loop);
  }
  function setRun(on, keep) {
    run = on; motion.setAttribute('aria-pressed', String(on)); motion.querySelector('span').textContent = 'Motion ' + (on ? 'on' : 'off');
    if (keep) try { localStorage.setItem('motion', on ? 'on' : 'off'); } catch (e) {}
  }
  motion.addEventListener('click', function () { setRun(!run, true); });
  proofs.forEach(function (b, k) { b.addEventListener('click', function () { t = run ? 0 : 0.5; go(k); wave(1); }); });

  // ---- 枠をつかんで動かす（広い画面だけ。リンクとボタンの上は除く） ----
  var page = $('.page'), items = Array.from(document.querySelectorAll('[data-frame]'));
  function labels() {
    var o = page.getBoundingClientRect();
    items.forEach(function (e) {
      var l = e.querySelector('.sel i'), q = e.getBoundingClientRect(), r = Math.round;
      if (l) l.textContent = e.dataset.frame + ' ' + r(q.left - o.left) + ',' + r(q.top - o.top) + ' ' + r(q.width) + '×' + r(q.height);
    });
  }
  items.forEach(function (e) {
    var d = [0, 0];
    e.addEventListener('pointerdown', function (p) {
      if (p.button || p.target.closest('a,button') || window.innerWidth <= 1080) return;
      var x = p.clientX - d[0], y = p.clientY - d[1];
      function mv(m) { d = [m.clientX - x, m.clientY - y]; e.style.translate = d[0] + 'px ' + d[1] + 'px'; labels(); }
      function up() { window.removeEventListener('pointermove', mv); window.removeEventListener('pointerup', up); window.removeEventListener('pointercancel', up); }
      window.addEventListener('pointermove', mv); window.addEventListener('pointerup', up); window.addEventListener('pointercancel', up);
      p.preventDefault();
    });
  });
  window.addEventListener('resize', function () { if (window.innerWidth <= 1080) items.forEach(function (e) { e.style.translate = ''; }); labels(); if (spec[i]) paint(Math.floor(t * (S.ROWS - 1))); });
  window.addEventListener('load', labels);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(labels);

  var saved = null; try { saved = localStorage.getItem('motion'); } catch (e) {}
  var still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (saved ? saved === 'off' : still) { t = 0.5; setRun(false); }
  go(0); labels(); requestAnimationFrame(loop);
})();
