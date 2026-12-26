(function () {
  'use strict';
  var calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var $ = function (q, el) { return (el || document).querySelector(q); };
  var $$ = function (q, el) { return Array.prototype.slice.call((el || document).querySelectorAll(q)); };

  /* 1. 휴대폰 메뉴 */
  var menu = $('#menu'), opener = $('[data-menu-open]'), closer = $('[data-menu-close]');
  if (menu && opener && closer) {
    var toggle = function (on) {
      menu.hidden = !on;
      opener.setAttribute('aria-expanded', String(on));
      document.documentElement.style.overflow = on ? 'hidden' : '';
      (on ? closer : opener).focus();
    };
    opener.addEventListener('click', function () { toggle(true); });
    closer.addEventListener('click', function () { toggle(false); });
    menu.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') { toggle(false); return; }
      if (e.key !== 'Tab') return;
      var f = $$('a,button', menu), first = f[0], last = f[f.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    });
    window.matchMedia('(min-width: 900px)').addEventListener('change', function (m) { if (m.matches && !menu.hidden) toggle(false); });
  }

  /* 2. 메인 첫 화면 영상. 재생이 안 되면 뒤의 정지 그림이 보인다. */
  var film = $('[data-film]');
  if (film) {
    if (calm) { film.pause(); film.style.display = 'none'; }
    else {
      film.muted = true;
      film.addEventListener('playing', function () { var s = film.previousElementSibling; if (s) s.style.visibility = 'hidden'; }, { once: true });
      var p = film.play();
      if (p && p.catch) p.catch(function () { film.style.display = 'none'; });
    }
  }

  /* 3. 경력 숫자: 화면에 들어오면 0에서 한 번만 올라간다. */
  var facts = $('[data-facts]');
  if (facts && !calm && 'IntersectionObserver' in window) {
    var list = $$('dd > span', facts).map(function (el) { return { el: el, text: el.textContent, to: Number(el.textContent.replace(/[^0-9]/g, '')) }; }).filter(function (x) { return x.to > 0; });
    var ready = false, played = false, timer;
    var play = function () {
      if (played) return;
      played = true; fo.disconnect();
      var start = performance.now(), time = 2200;
      requestAnimationFrame(function step(now) {
        var t = Math.min(1, Math.max(0, (now - start) / time)), e = 1 - Math.pow(1 - t, 4);
        list.forEach(function (x) { x.el.textContent = t < 1 ? Math.floor(x.to * e).toLocaleString('en-US') : x.text; });
        if (t < 1) requestAnimationFrame(step);
      });
    };
    var fo = new IntersectionObserver(function (seen) {
      var x = seen[seen.length - 1];
      if (!x.isIntersecting || played) return;
      if (!ready) { ready = true; list.forEach(function (y) { y.el.textContent = '0'; }); }
      if (x.intersectionRatio >= 0.6) play();
      else { clearTimeout(timer); timer = setTimeout(play, 900); }
    }, { threshold: [0, 0.6] });
    fo.observe(facts);
  }

  /* 4. 3년 연속 1위 엠블럼: 빛이 한 번 지나간다. */
  var emblem = $('[data-emblem]'), sheen = emblem && $('[data-sheen]', emblem);
  if (sheen && !calm && 'IntersectionObserver' in window && sheen.animate) {
    var io = new IntersectionObserver(function (seen) {
      if (!seen.some(function (x) { return x.isIntersecting; })) return;
      io.disconnect();
      sheen.animate([{ opacity: 1, transform: 'translateX(-130%) rotate(18deg)' }, { opacity: 1, transform: 'translateX(260%) rotate(18deg)' }],
        { duration: 2200, delay: 350, easing: 'cubic-bezier(.45,.05,.35,1)' });
    }, { threshold: 0.6 });
    io.observe(emblem);
  }

  /* 5. 문의 양식: 기존 구글 시트 "드에프 홈페이지 문의"로 접수한다. 칸 이름은 접수 코드와 맞춰야 한다. */
  var INQUIRY_URL = 'https://script.google.com/macros/s/AKfycbwk3QnIo4NJyg2U3ukPYUYVvhkA3EmAPKzzzHhrm10UzIK57fWAzpuEALSWobkl6zMe6w/exec';
  var MAX_FILES = 5, MAX_BYTES = 25 * 1024 * 1024;
  function picked(fd) { return fd.getAll('file').filter(function (x) { return x && x.size > 0; }); }
  function tooBig(list) { return list.length > MAX_FILES || list.reduce(function (n, x) { return n + x.size; }, 0) > MAX_BYTES; }
  function base64(file) {
    return new Promise(function (ok, no) {
      var r = new FileReader();
      r.onload = function () { ok(String(r.result).split(',')[1] || ''); };
      r.onerror = function () { no(r.error); };
      r.readAsDataURL(file);
    });
  }
  function deliver(fd) {
    var files = picked(fd), get = function (k) { return String(fd.get(k) || '').trim(); }, body = new URLSearchParams();
    var add = function (k, v) { body.append(k, v); };
    add('area', get('area'));
    add('company', get('company')); add('name', get('person')); add('tel', get('phone')); add('email', get('email'));
    add('web', get('site')); add('revenue', get('sales')); add('channel', fd.getAll('channel').join(', ')); add('message', get('message'));
    return Promise.all(files.map(base64)).then(function (data) {
      data.forEach(function (x, i) {
        add('file' + i + '_name', files[i].name);
        add('file' + i + '_type', files[i].type || 'application/octet-stream');
        add('file' + i + '_data', x);
      });
      add('page', location.pathname);
      return fetch(INQUIRY_URL, { method: 'POST', body: body });
    }).then(function (r) { return r.json(); }).then(function (d) {
      if (!d || !d.ok) throw new Error('접수 실패: ' + (d && d.error));
    });
  }
  var form = $('[data-form]');
  if (form) {
    var need = ['company', 'person', 'phone', 'email', 'sales', 'channel', 'message', 'agree'];
    var button = $('[data-send]', form), failed = $('[data-failed]', form), done = $('[data-done]');
    var nodes = function (k) { return $$('[name="' + k + '"]', form); };
    var mark = function (k, bad) {
      nodes(k).forEach(function (n) { n.setAttribute('aria-invalid', String(bad)); });
      $('[data-err="' + k + '"]', form).hidden = !bad;
    };
    var empty = function (k) { return !nodes(k).some(function (n) { return n.type === 'checkbox' ? n.checked : n.value.trim() && (k !== 'email' || n.validity.valid); }); };
    need.forEach(function (k) { nodes(k).forEach(function (n) { n.addEventListener('change', function () { if (!empty(k)) mark(k, false); }); }); });
    form.elements.file.addEventListener('change', function () { mark('file', tooBig(picked(new FormData(form)))); });
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      if (button.disabled) return;
      failed.hidden = true;
      need.forEach(function (k) { mark(k, empty(k)); });
      var first = need.filter(empty)[0];
      if (first) { nodes(first)[0].focus(); return; }
      if (tooBig(picked(new FormData(form)))) { mark('file', true); form.elements.file.focus(); return; }
      button.disabled = true; button.textContent = '보내는 중입니다';
      deliver(new FormData(form)).then(function () {
        form.hidden = true; done.hidden = false; done.focus();
      }).catch(function (err) {
        console.error(err);
        failed.hidden = false; button.disabled = false; button.textContent = '문의 보내기';
      });
    });
  }
})();
