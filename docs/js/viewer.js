// 作品ページ：大きな写真・矢印・サムネイル、写真の下の可変濃度の帯
(function () {
  'use strict';
  var v = document.querySelector('[data-viewer]');
  if (!v) return;
  var q = function (s) { return v.querySelector(s); };
  var img = q('[data-viewer-img]'), box = q('[data-viewer-photo]'), cap = q('[data-viewer-caption]'), num = q('[data-viewer-counter]'),
    tag = q('[data-viewer-tag]'), dens = q('[data-viewer-density]'), thumbs = Array.from(v.querySelectorAll('[data-thumb]')), n = thumbs.length, cur = 0;

  function go(i) {
    cur = (i + n) % n;
    var d = thumbs[cur].dataset;
    img.src = d.full; img.alt = d.alt || ''; box.style.setProperty('--r', d.w / d.h);
    cap.textContent = d.caption || ''; num.textContent = (cur + 1) + ' / ' + n;
    tag.textContent = 'photo ' + (cur + 1) + '/' + n + ' ' + d.w + '×' + d.h;
    thumbs.forEach(function (e, k) { e.classList.toggle('is-active', k === cur); if (k === cur) e.setAttribute('aria-current', 'true'); else e.removeAttribute('aria-current'); });
    if (window.Signal) window.Signal.density(dens, thumbs[cur].querySelector('img'));
  }
  thumbs.forEach(function (e, k) { e.addEventListener('click', function () { go(k); }); });
  var p = q('[data-viewer-prev]'), x = q('[data-viewer-next]');
  if (p) p.addEventListener('click', function () { go(cur - 1); });
  if (x) x.addEventListener('click', function () { go(cur + 1); });
  if (n) go(0);
})();
