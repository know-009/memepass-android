/* =========================================================
   밈패스 라이브 데이터 (Firebase Realtime Database)
   - 앱 실행 시 백그라운드에서 /memepass/data.json 을 받아
     메인 스토리 10 · 신조어 30 · 주간 순위를 최신 내용으로 다시 그린다.
   - 네트워크가 없거나 실패하면 앱에 들어 있는 기본 데이터를 그대로 쓴다.
   - 화면 모양/동작은 index.html 이 만든 그대로이고, 이 스크립트는
     데이터가 바뀌었을 때만 그 자리를 새 값으로 채운다.
   ========================================================= */
(function () {
  var DATA_URL = "https://know-shared-memo-default-rtdb.firebaseio.com/memepass/data.json";
  var CACHE_KEY = "memepass.live.v1";
  var REFRESH_MS = 5 * 60 * 1000;   // 앱이 켜져 있는 동안 5분마다 새로 확인

  var ARCH_NOTE =
    '<div class="arch-note">📚 <b>6개월치 주간 순위</b> 아카이브. 2026년 7월부터 이번 주까지 ' +
    '그 주에 뜨거웠던 <b>밈과 유행</b>만 모아 뒀다. (신조어는 💬 신조어 30 탭에)</div>';

  var SIDE_ICONS = {
    yt: '<svg class="side-ico" viewBox="0 0 24 24" aria-hidden="true"><rect x="2" y="5" width="20" height="14" rx="4.5" fill="none" stroke="currentColor" stroke-width="1.9"/><path d="M10 9.1 L16.2 12 L10 14.9 Z" fill="currentColor"/></svg>',
    ig: '<svg class="side-ico" viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5.5" fill="none" stroke="currentColor" stroke-width="1.9"/><circle cx="12" cy="12" r="4.1" fill="none" stroke="currentColor" stroke-width="1.9"/><circle cx="17.3" cy="6.8" r="1.35" fill="currentColor"/></svg>',
    tt: '<svg class="side-ico" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="9" cy="17.4" r="2.9"/><path d="M11.9 17.4V4.9"/><path d="M11.9 5.6c3.1 1.4 4.4 3.4 5 6.2"/></svg>'
  };
  var BAR = '<div class="bar-track"><div class="bar-fill"></div></div>';
  var KIND_LABEL = { meme: '밈', trend: '유행' };

  var ESC = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#x27;' };
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return ESC[c]; });
  }
  function pad2(n) { return (n < 10 ? '0' : '') + n; }
  function repeat(s, n) { var out = ''; for (var i = 0; i < n; i++) out += s; return out; }

  /* ---------------------------------------------------------
     사진 주소 고르기 (index.html 의 itemSrc 와 같은 규칙)
     - 라이브 데이터에 원격 주소가 있으면 그것을 쓴다:
       item.imgUrl  또는  http(s):// 로 시작하는 item.img
     - 없으면 앱에 들어 있는 로컬 썸네일(img_01~10.jpg)을 쓴다.
     - 원격 사진을 못 불러오면(onerror) 로컬 썸네일로 되돌린다.
     --------------------------------------------------------- */
  var LOCAL_THUMBS = 10;
  function isRemoteSrc(u) { return /^https?:\/\//i.test(String(u == null ? '' : u)); }
  function localThumb(i) {
    var n = (((Number(i) || 0) % LOCAL_THUMBS) + LOCAL_THUMBS) % LOCAL_THUMBS + 1;
    return 'img_' + pad2(n) + '.jpg';
  }
  function itemSrc(item, i) {
    if (!item) return localThumb(i);
    if (isRemoteSrc(item.imgUrl)) return String(item.imgUrl);
    if (isRemoteSrc(item.img)) return String(item.img);
    if (item.img) return String(item.img);
    return localThumb(i);
  }
  function itemFallback(item, i) {
    if (item && item.img && !isRemoteSrc(item.img)) return String(item.img);
    return localThumb(i);
  }
  /* 원격 사진 로드 실패 → 그 자리의 로컬 썸네일로 (폴백도 실패하면 그대로 둔다) */
  function wireImgFallback(root) {
    var imgs = root.querySelectorAll('img.meme-thumb');
    for (var i = 0; i < imgs.length; i++) {
      (function (img) {
        if (img.getAttribute('data-fb-wired') === '1') return;
        img.setAttribute('data-fb-wired', '1');
        img.addEventListener('error', function () {
          var fb = img.getAttribute('data-fb');
          if (fb && img.getAttribute('src') !== fb) img.src = fb;
        });
      })(imgs[i]);
    }
  }
  function q(name) {
    /* 파이썬 urllib.parse.quote(safe='') 과 같은 규칙: ! ' ( ) * 도 %XX 로 */
    return encodeURIComponent(String(name)).replace(/[!'()*]/g, function (c) {
      return '%' + c.charCodeAt(0).toString(16).toUpperCase();
    });
  }

  function rowHtml(rowcls, linkcls, urls) {
    var parts = ['<div class="' + rowcls + '">'];
    [['yt', '▶ 유튜브'], ['ig', '📷 인스타'], ['tt', '♪ 틱톡']].forEach(function (p) {
      parts.push('<a class="' + linkcls + ' ' + p[0] + '" href="' + esc(urls[p[0]]) + '">' + esc(p[1]) + '</a>');
    });
    parts.push('</div>');
    return parts.join('');
  }

  function sideLinksHtml(items) {
    return items.map(function (it, i) {
      var urls = { yt: it.yt, ig: it.ig, tt: it.tt };
      var g = '<div class="side-links-group' + (i === 0 ? ' active' : '') + '" data-idx="' + i + '">';
      [['yt', '유튜브'], ['ig', '인스타'], ['tt', '틱톡']].forEach(function (p) {
        g += '<a class="side-link" href="' + esc(urls[p[0]]) + '" aria-label="' + esc(p[1]) + '">' +
          SIDE_ICONS[p[0]] + '<span>' + esc(p[1]) + '</span></a>';
      });
      return g + '</div>';
    }).join('');
  }

  function memeListHtml(items) {
    return items.map(function (it, i) {
      var urls = { yt: it.yt, ig: it.ig, tt: it.tt };
      var s = '<div class="meme-card' + (i === 0 ? ' current' : '') + '" data-idx="' + i + '">';
      s += '<button class="meme-row" type="button" data-idx="' + i + '" title="' + esc(it.title) + '">';
      s += '<span class="meme-rank">' + pad2(i + 1) + '</span>';
      s += '<img class="meme-thumb" src="' + esc(itemSrc(it, i)) + '" data-fb="' + esc(itemFallback(it, i)) +
        '" alt="" loading="lazy">';
      s += '<span class="meme-body"><span class="meme-name">' + esc(it.title) + '</span>' +
        '<span class="meme-sub">' + esc(it.sub) + '</span></span></button>';
      s += rowHtml('meme-links', 'meme-link', urls);
      return s + '</div>';
    }).join('');
  }

  function wordListHtml(words) {
    return words.map(function (w, n) {
      return '<article class="wd-item">' +
        '<div class="wd-top"><span class="wd-idx">' + pad2(n + 1) + '</span>' +
        '<h3 class="wd-w">' + esc(w.w) + '</h3>' +
        '<span class="wd-when">' + esc(w.when) + ' 유행</span></div>' +
        '<p class="wd-desc">' + esc(w.d) + '</p>' +
        '<p class="wd-ex"><b>예문</b> · ' + esc(w.ex) + '</p>' +
        '</article>';
    }).join('');
  }

  function archiveHtml(items, arch) {
    var chips = '<div class="chip-row" id="archChips">' + arch.map(function (p, i) {
      return '<button class="chip' + (i === 0 ? ' active' : '') + '" type="button" data-arch="' + i + '">' +
        esc(p.label + (p.live ? ' ★' : '')) + '</button>';
    }).join('') + '</div>';

    var blocks = arch.map(function (p, i) {
      var s = '<div class="arch-period-block' + (i === 0 ? ' active' : '') + '" data-arch="' + i + '">';
      s += '<div class="arch-head"><div class="arch-period">' + esc(p.label) + '</div>' +
        '<div class="arch-range">' + esc(p.range) + '</div></div>';
      s += '<div class="arch-tagline">' + esc(p.tag || '') + '</div><div class="arch-list">';
      if (p.live) {
        s += '<div class="arch-live-hint">이번 주 메인 스토리 ' + items.length + '개와 그대로 연결. ' +
          '카드를 누르면 그 페이지로, 아래 버튼은 해당 사이트로 바로 열린다.</div>';
        items.forEach(function (it, j) {
          var urls = { yt: it.yt, ig: it.ig, tt: it.tt };
          s += '<div class="wk-live-card"><button class="wk-live" type="button" data-idx="' + j + '">' +
            '<span class="wk-kind meme">밈</span>' +
            '<span class="wk-live-body"><span class="wk-name">' + pad2(j + 1) + ' ' + esc(it.title) + '</span>' +
            '<span class="wk-sub">' + esc(it.sub) + '</span></span>' +
            '<span class="wk-arrow">›</span></button>';
          s += rowHtml('wk-links', 'wk-link', urls);
          s += '</div>';
        });
      } else {
        (p.items || []).forEach(function (e, n) {
          var yt = 'https://www.youtube.com/results?search_query=' + q(e.name);
          s += '<article class="wk-card"><div class="wk-top"><span class="wk-rank">' + pad2(n + 1) + '</span>' +
            '<span class="wk-kind ' + esc(e.kind) + '">' + esc(KIND_LABEL[e.kind] || '밈') + '</span>' +
            '<span class="wk-name">' + esc(e.name) + '</span></div>';
          s += '<p class="wk-desc">' + esc(e.desc) + '</p>';
          s += '<div class="wk-links"><a class="wk-link yt single" href="' + esc(yt) + '">▶ 유튜브에서 더 보기</a></div>';
          s += '</article>';
        });
      }
      return s + '</div></div>';
    }).join('');

    return ARCH_NOTE + chips + blocks;
  }

  function collect(list, nodes) {
    list.length = 0;
    for (var i = 0; i < nodes.length; i++) list.push(nodes[i]);
  }

  /* 데이터를 화면에 적용한다. 성공하면 true. */
  function apply(d) {
    if (!d || !Array.isArray(d.ITEMS) || !d.ITEMS.length) return false;
    var items = d.ITEMS;
    var words = Array.isArray(d.WORDS) ? d.WORDS : [];
    var arch = Array.isArray(d.ARCHIVE) ? d.ARCHIVE : [];

    var pr = document.getElementById('progressRow');
    var sideEl = document.getElementById('sideLinks');
    var memeEl = document.getElementById('memeList');
    var wordEl = document.getElementById('wordList');
    var panel = document.getElementById('panelArchive');
    if (!pr || !sideEl || !memeEl || !wordEl || !panel) return false;

    // 메인 스토리 데이터 · 개수
    ITEMS.length = 0;
    for (var i = 0; i < items.length; i++) ITEMS.push(items[i]);
    try { TOTAL = ITEMS.length; } catch (e) { /* 구버전 번들이면 그대로 둔다 */ }

    // 진행 바
    pr.innerHTML = repeat(BAR, ITEMS.length);
    collect(bars, pr.querySelectorAll('.bar-fill'));

    // 사진 옆 링크 (유튜브 · 인스타 · 틱톡)
    sideEl.innerHTML = sideLinksHtml(ITEMS);
    collect(sideGroups, sideEl.querySelectorAll('.side-links-group'));

    // 탭1: 이번 주 밈
    memeEl.innerHTML = memeListHtml(ITEMS);
    wireImgFallback(memeEl);
    collect(memeCards, memeEl.querySelectorAll('.meme-card'));

    // 탭2: 신조어
    wordEl.innerHTML = wordListHtml(words);

    // 탭3: 주간 순위
    panel.innerHTML = archiveHtml(ITEMS, arch);
    collect(archChips, panel.querySelectorAll('#archChips .chip'));
    collect(archBlocks, panel.querySelectorAll('.arch-period-block'));

    // 새로 그린 기간 칩에도 클릭 동작을 붙인다 (원래 칩 줄은 다시 만들 때 사라진다)
    var chipRow = panel.querySelector('#archChips');
    if (chipRow) {
      chipRow.addEventListener('click', function (e) {
        var t = e.target;
        if (!(t instanceof Element)) return;
        var chip = t.closest('.chip');
        if (!chip) return;
        setArch(Number(chip.dataset.arch));
      });
    }

    // 지금 보고 있던 자리를 유지한 채 다시 그린다
    if (typeof idx === 'number') idx = Math.min(idx, TOTAL - 1);
    progress = 0;
    render();
    setArch(0);
    return true;
  }

  function signature(d) {
    try {
      return JSON.stringify([d.ITEMS, d.WORDS, d.ARCHIVE]);
    } catch (e) { return ''; }
  }
  var lastKey = null;

  function applyIfNew(d) {
    var key = signature(d);
    if (key && key === lastKey) return false;
    if (!apply(d)) return false;
    lastKey = key;
    return true;
  }

  /* ---------- 가져오기: 앱 안에서는 네이티브 브리지, 아니면 fetch ---------- */
  var pending = {};
  var seq = 0;

  window.__memepassLive = function (id, ok, text) {
    var cb = pending[id];
    if (!cb) return;
    delete pending[id];
    cb(!!ok, text || '');
  };

  function viaNative(url) {
    return new Promise(function (resolve) {
      var id = 'mp' + (++seq);
      var timer = setTimeout(function () {
        if (pending[id]) { delete pending[id]; resolve({ ok: false, text: 'timeout' }); }
      }, 12000);
      pending[id] = function (ok, text) {
        clearTimeout(timer);
        resolve({ ok: ok, text: text });
      };
      try {
        window.AndroidLive.get(id, url);
      } catch (e) {
        clearTimeout(timer);
        delete pending[id];
        resolve({ ok: false, text: 'bridge' });
      }
    });
  }

  function viaFetch(url) {
    return fetch(url, { cache: 'no-store' }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.text().then(function (t) { return { ok: true, text: t }; });
    }).catch(function (e) {
      return { ok: false, text: String(e && e.message || e) };
    });
  }

  function getData() {
    var url = DATA_URL + (DATA_URL.indexOf('?') < 0 ? '?' : '&') + 't=' + Date.now();
    var hasNative = !!(window.AndroidLive && typeof window.AndroidLive.get === 'function');
    if (hasNative) {
      return viaNative(url).then(function (r) {
        return r.ok ? r : viaFetch(url);
      });
    }
    return viaFetch(url);
  }

  function readCache() {
    try {
      var t = localStorage.getItem(CACHE_KEY);
      return t ? JSON.parse(t) : null;
    } catch (e) { return null; }
  }
  function writeCache(text) {
    try { localStorage.setItem(CACHE_KEY, text); } catch (e) { /* 용량 부족 등은 무시 */ }
  }

  function refresh() {
    getData().then(function (r) {
      if (!r.ok || !r.text) return;
      var d;
      try { d = JSON.parse(r.text); } catch (e) { return; }
      if (applyIfNew(d)) writeCache(JSON.stringify(d));
    }).catch(function () { /* 실패하면 번들 기본 데이터 그대로 */ });
  }

  /* 테스트/디버그용 손잡이 (앱 동작에는 영향 없음) */
  window.__memepassApply = apply;

  /* 안드로이드 뒤로가기: 전체보기가 열려 있으면 먼저 닫는다 */
  window.appBack = function () {
    try {
      if (document.getElementById('overviewSheet').classList.contains('open')) {
        closeOverview();
        return true;
      }
    } catch (e) { }
    return false;
  };

  function boot() {
    var cached = readCache();
    if (cached) applyIfNew(cached);      // 지난번에 받아 둔 최신 내용을 먼저 보여 준다
    refresh();                            // 그다음 네트워크에서 새 내용 확인
    setInterval(refresh, REFRESH_MS);
    document.addEventListener('visibilitychange', function () {
      if (!document.hidden) refresh();
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})();
