// 写真を「信号」として読むための共通の道具。
// 写真を足しても前処理はいらない。ブラウザが写真から直接計算する。
(function () {
  'use strict';
  var INK = [10, 58, 158], PAPER = [251, 251, 248];

  function ready(img) {
    return new Promise(function (ok, ng) {
      if (img.complete && img.naturalWidth) return ok(img);
      if (img.complete && img.currentSrc) return ng();
      img.addEventListener('load', function () { ok(img); }, { once: true });
      img.addEventListener('error', ng, { once: true });
    });
  }

  // 写真を w×h に切り抜いて（object-fit: cover と同じ）明るさ 0–1 の並びにする
  function gray(img, w, h) {
    var c = document.createElement('canvas'); c.width = w; c.height = h;
    var x = c.getContext('2d', { willReadFrequently: true });
    var s = Math.max(w / img.naturalWidth, h / img.naturalHeight);
    var dw = img.naturalWidth * s, dh = img.naturalHeight * s;
    x.imageSmoothingQuality = 'high';
    x.drawImage(img, (w - dw) / 2, (h - dh) / 2, dw, dh);
    var d = x.getImageData(0, 0, w, h).data, g = new Float32Array(w * h);
    for (var i = 0; i < g.length; i++) g[i] = (d[i * 4] * 0.299 + d[i * 4 + 1] * 0.587 + d[i * 4 + 2] * 0.114) / 255;
    return g;
  }

  // 青一色の網点。.ht の中の写真に重ねる
  function halftone(box) {
    var img = box.querySelector('img');
    if (!img || box.querySelector('canvas')) return;
    ready(img).then(function () {
      var w = Math.max(200, Math.round(box.clientWidth * 2)), h = Math.round(w / 1.5), g = gray(img, w, h);
      var o = Array.from(g).filter(function (_, i) { return i % 7 === 0; }).sort(function (a, b) { return a - b; });
      var lo = o[Math.floor(o.length * 0.02)], hi = o[Math.floor(o.length * 0.98)], k = 1 / Math.max(0.05, hi - lo);
      var md = Math.max(0.12, Math.min(1, (o[o.length >> 1] - lo) * k)), gm = md < 0.5 ? Math.log(0.56) / Math.log(md) : 1;
      var c = document.createElement('canvas'); c.width = w; c.height = h; c.setAttribute('aria-hidden', 'true');
      var x = c.getContext('2d'), im = x.createImageData(w, h), d = im.data, f = 2 * Math.PI * Math.SQRT1_2 / 4.8;
      for (var y = 0; y < h; y++) for (var q = 0; q < w; q++) {
        var i = y * w + q, v = Math.pow(Math.min(1, Math.max(0, (g[i] - lo) * k)), gm);
        var s = (Math.cos((q + y) * f) + Math.cos((y - q) * f)) / 4 + 0.5;      // 45度に傾いた網点の高さ
        var a = Math.min(1, Math.max(0, (s - (0.05 + 0.9 * v)) * 4 + 0.5));
        for (var n = 0; n < 3; n++) d[i * 4 + n] = PAPER[n] + (INK[n] - PAPER[n]) * a;
        d[i * 4 + 3] = 255;
      }
      x.putImageData(im, 0, 0);
      box.appendChild(c);
    }).catch(function () {});
  }

  function ink(v) {
    return 'rgb(' + PAPER.map(function (p, n) { return Math.round(p + (INK[n] - p) * v); }).join(',') + ')';
  }

  // 写真の中央の横一列を、縞の濃さで表す（可変濃度式）
  function density(canvas, img) {
    return ready(img).then(function () {
      var n = 180, g = gray(img, n, 60), r = new Float32Array(n), lo = 1, hi = 0, i, y;
      for (i = 0; i < n; i++) { for (y = 27; y < 33; y++) r[i] += g[y * n + i] / 6; lo = Math.min(lo, r[i]); hi = Math.max(hi, r[i]); }
      canvas.width = 1440; canvas.height = 4;
      var x = canvas.getContext('2d');
      for (i = 0; i < n; i++) { x.fillStyle = ink(0.05 + 0.95 * (1 - (r[i] - lo) / (hi - lo + 1e-6))); x.fillRect(i * 8, 0, 9, 4); }
    }).catch(function () {});
  }

  // 写真を上から 60 段に分け、横一列ごとの明暗を 72 本の周波数成分にする
  var ROWS = 60, BINS = 72, N = 1024;
  function spectrum(img) {
    var g = gray(img, N, Math.round(N / 1.5)), H = Math.round(N / 1.5), out = new Float32Array(ROWS * BINS);
    var re = new Float32Array(N), im = new Float32Array(N), mag = new Float32Array(N / 2);
    for (var r = 0; r < ROWS; r++) {
      var y = Math.floor((r + 0.5) * H / ROWS), m = 0, i, b;
      for (i = 0; i < N; i++) { re[i] = (g[(y - 1) * N + i] + g[y * N + i] + g[(y + 1) * N + i]) / 3; m += re[i] / N; }
      for (i = 0; i < N; i++) { re[i] = (re[i] - m) * (0.5 - 0.5 * Math.cos(2 * Math.PI * i / (N - 1))); im[i] = 0; }
      fft(re, im);
      for (i = 0; i < N / 2; i++) mag[i] = Math.hypot(re[i], im[i]) * 1200 / N;
      for (b = 0; b < BINS; b++) {
        var a = 1.5 * Math.pow(400 / 1.5, b / BINS), z = 1.5 * Math.pow(400 / 1.5, (b + 1) / BINS), c = Math.sqrt(a * z), f = Math.floor(c);
        var v = mag[f] + (mag[f + 1] - mag[f]) * (c - f);
        for (i = Math.ceil(a); i < z; i++) v = Math.max(v, mag[i]);
        // 高い周波数ほど弱く出るので、見やすいよう全体の傾きを補正する
        out[r * BINS + b] = Math.min(1, Math.max(0, (20 * Math.log10(v + 1e-3) + 0.385 * (b - BINS / 2) + 10.1) / 36.5));
      }
    }
    return out;
  }
  function fft(re, im) {
    var n = re.length, i, j, k, l, t;
    for (i = 1, j = 0; i < n; i++) {
      for (k = n >> 1; j & k; k >>= 1) j ^= k;
      j ^= k;
      if (i < j) { t = re[i]; re[i] = re[j]; re[j] = t; t = im[i]; im[i] = im[j]; im[j] = t; }
    }
    for (l = 2; l <= n; l <<= 1) for (k = 0; k < l / 2; k++) {
      var c = Math.cos(-2 * Math.PI * k / l), s = Math.sin(-2 * Math.PI * k / l);
      for (i = k; i < n; i += l) {
        j = i + l / 2;
        var a = re[j] * c - im[j] * s, b = re[j] * s + im[j] * c;
        re[j] = re[i] - a; im[j] = im[i] - b; re[i] += a; im[i] += b;
      }
    }
  }

  window.Signal = { ready: ready, gray: gray, halftone: halftone, density: density, spectrum: spectrum, ink: ink, ROWS: ROWS, BINS: BINS };
  document.querySelectorAll('.ht').forEach(halftone);
})();
