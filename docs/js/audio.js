// 作品の音：音声ファイルの実際の波形を可変面積式（音の強さ＝帯の太さ）で描き、再生する
(function () {
  'use strict';
  function mmss(s) { s = Math.floor(s || 0); return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); }
  document.querySelectorAll('[data-audio]').forEach(function (f) {
    var a = f.querySelector('audio'), c = f.querySelector('canvas'), btn = f.querySelector('.audio__play'), seek = f.querySelector('.audio__seek'), time = f.querySelector('.audio__time'), peaks = null;
    function draw() {
      var r = Math.min(2, window.devicePixelRatio || 1), w = c.width = Math.round(c.clientWidth * r), h = c.height = Math.round(c.clientHeight * r), x = c.getContext('2d'), at = a.duration ? a.currentTime / a.duration * w : 0, i;
      if (!peaks) { x.fillStyle = '#fbfbf8'; x.fillRect(0, h / 2 - r, w, 2 * r); return; }
      for (i = 0; i < w; i++) { var p = Math.max(r, peaks[Math.floor(i / w * peaks.length)] * h * 0.44); x.fillStyle = i < at ? '#fbfbf8' : '#8fb0e8'; x.fillRect(i, h / 2 - p, 1, 2 * p); }
      if (at) { x.fillStyle = '#fbfbf8'; x.fillRect(at, 0, 2 * r, h); }
    }
    function tick() { time.textContent = mmss(a.currentTime) + ' / ' + mmss(a.duration); if (a.duration) seek.value = a.currentTime / a.duration * 1000; draw(); if (!a.paused) requestAnimationFrame(tick); }
    btn.addEventListener('click', function () { if (a.paused) a.play(); else a.pause(); });
    ['play', 'pause', 'ended'].forEach(function (e) { a.addEventListener(e, function () { f.classList.toggle('is-playing', !a.paused); btn.setAttribute('aria-label', a.paused ? '音声を再生' : '音声を一時停止'); tick(); }); });
    a.addEventListener('loadedmetadata', tick);
    seek.addEventListener('input', function () { if (a.duration) { a.currentTime = seek.value / 1000 * a.duration; tick(); } });
    window.addEventListener('resize', draw); draw(); if (a.readyState) tick();
    var AC = window.AudioContext || window.webkitAudioContext;
    if (AC && window.fetch) fetch(a.currentSrc || a.src).then(function (r) { return r.arrayBuffer(); }).then(function (b) { return new AC().decodeAudioData(b); }).then(function (d) {
      var s = d.getChannelData(0), n = 1200, k = s.length / n, m = 0, i, j; peaks = new Float32Array(n);
      for (i = 0; i < n; i++) { for (j = Math.floor(i * k); j < (i + 1) * k; j += 4) peaks[i] = Math.max(peaks[i], Math.abs(s[j] || 0)); m = Math.max(m, peaks[i]); }
      for (i = 0; i < n; i++) peaks[i] /= m || 1;
      draw();
    }).catch(function () {});
  });
})();
