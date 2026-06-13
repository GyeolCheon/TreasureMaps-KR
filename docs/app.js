// 보물지도 파인더 — 정적 뷰어 (vanilla JS, 의존성 없음)
'use strict';

const EXP_ORDER = ['신생', '창천', '홍련', '칠흑', '효월', '황금'];
const state = { db: null, exp: null, tierId: null, q: '' };

const $ = (s) => document.querySelector(s);

async function init() {
  try {
    const res = await fetch('db/treasures.json');
    if (!res.ok) throw new Error('HTTP ' + res.status);
    state.db = await res.json();
  } catch (e) {
    $('#detail').innerHTML = `<p class="hint err">데이터를 불러오지 못했습니다 (${e.message}).<br>
      로컬에서는 <code>python -m http.server</code> 로 열어주세요 (file:// 직접 열기는 차단됨).</p>`;
    return;
  }
  $('#stat').textContent =
    `${state.db.tier_count}개 티어 · ${state.db.spot_count}개 발굴 지점`;
  renderTabs();
  renderTierList();

  $('#search').addEventListener('input', (e) => {
    state.q = e.target.value.trim().toLowerCase();
    renderTierList();
  });

  // 딥링크: #tier-<id> 로 해당 티어 자동 선택 (공유/북마크)
  selectFromHash();
  window.addEventListener('hashchange', selectFromHash);
}

function selectFromHash() {
  const m = /^#tier-(\d+)$/.exec(location.hash);
  if (!m) return;
  const t = state.db.tiers.find((x) => x.id === +m[1]);
  if (t) { state.tierId = t.id; state.exp = t.expansion; renderTabs(); renderTierList(); renderDetail(t); }
}

function tiersFor(exp) {
  return state.db.tiers.filter((t) => !exp || t.expansion === exp);
}

function renderTabs() {
  const tabs = $('#exp-tabs');
  const exps = EXP_ORDER.filter((e) => state.db.tiers.some((t) => t.expansion === e));
  tabs.innerHTML = '';
  const mk = (label, val) => {
    const b = document.createElement('button');
    b.textContent = label;
    b.className = 'tab' + (state.exp === val ? ' on' : '');
    b.onclick = () => { state.exp = val; renderTabs(); renderTierList(); };
    tabs.appendChild(b);
  };
  mk('전체', null);
  exps.forEach((e) => mk(e, e));
}

function renderTierList() {
  const wrap = $('#tier-list');
  wrap.innerHTML = '';
  let tiers = tiersFor(state.exp);
  if (state.q) {
    tiers = tiers.filter((t) =>
      (t.name || '').toLowerCase().includes(state.q) ||
      (t.name_en || '').toLowerCase().includes(state.q) ||
      t.expansion.toLowerCase().includes(state.q));
  }
  if (!tiers.length) {
    wrap.innerHTML = '<p class="hint">검색 결과 없음.</p>';
    return;
  }
  tiers.forEach((t) => {
    const el = document.createElement('button');
    el.className = 'tier' + (state.tierId === t.id ? ' on' : '');
    el.innerHTML =
      `${t.icon ? `<img src="${t.icon}" alt="" loading="lazy">` : ''}
       <span class="tname">${t.name || t.name_en}</span>
       <span class="tmeta">${t.expansion} · ${t.spot_count}지점</span>`;
    el.onclick = () => {
      state.tierId = t.id;
      history.replaceState(null, '', '#tier-' + t.id);
      renderTierList(); renderDetail(t);
    };
    wrap.appendChild(el);
  });
}

function mapZone(mid) {
  const m = state.db.maps[mid];
  return (m && (m.zone || m.zone_en)) || '?';
}

// 맵좌표 → 이미지 0~1 비율: (좌표-1) × (SizeFactor/100) / 41
function frac(coord, sizeFactor) {
  return ((coord - 1) * (sizeFactor / 100) / 41) * 100;
}

function renderDetail(t, mapId) {
  const d = $('#detail');
  // 맵(=지역)별 그룹핑
  const byMap = new Map();
  t.spots.forEach((s) => {
    if (!byMap.has(s.map_id)) byMap.set(s.map_id, []);
    byMap.get(s.map_id).push(s);
  });
  const mapIds = [...byMap.keys()].sort((a, b) => mapZone(a).localeCompare(mapZone(b), 'ko'));
  const cur = byMap.has(mapId) ? mapId : mapIds[0];
  const meta = state.db.maps[cur] || {};
  const sf = meta.size_factor || 100;
  const spots = byMap.get(cur).slice().sort((a, b) => a.x - b.x || a.y - b.y);

  let html = `<div class="dhead">
      ${t.icon ? `<img src="${t.icon}" alt="">` : ''}
      <div>
        <h2>${t.name || t.name_en}</h2>
        <p class="den">${t.name_en} · ${t.expansion} · ${t.spot_count}개 지점 · ${mapIds.length}개 지역</p>
      </div>
    </div>`;

  // 지역 칩
  html += `<div class="zones">` + mapIds.map((mid) =>
    `<button class="zchip${mid === cur ? ' on' : ''}" data-map="${mid}">${mapZone(mid)} <span>(${byMap.get(mid).length})</span></button>`
  ).join('') + `</div>`;

  // 좌측: 전체 맵 + 마커 / 우측: 번호별 확대 지도
  const Z = 5; // 확대 카드 배율 (맵의 1/Z 영역 표시)
  html += `<div class="mapwrap">
      <div class="mapbox">
        ${meta.image ? `<img class="maptile" src="${meta.image}" alt="${mapZone(cur)} 지도" draggable="false">`
                     : `<div class="noimg">지도 이미지 없음</div>`}
        ${spots.map((s, i) =>
          `<button class="mark" data-i="${i}" style="left:${frac(s.x, sf).toFixed(2)}%;top:${frac(s.y, sf).toFixed(2)}%">${i + 1}</button>`
        ).join('')}
      </div>
      <div class="zoomgrid">
        ${spots.map((s, i) => {
          const fx = frac(s.x, sf) / 100, fy = frac(s.y, sf) / 100;
          // 지점(fx,fy)이 카드 중앙에 오도록 Z배 이미지를 이동
          const lx = ((0.5 - fx * Z) * 100).toFixed(2);
          const ly = ((0.5 - fy * Z) * 100).toFixed(2);
          const tile = meta.image
            ? `<img class="ztile" src="${meta.image}" alt="" draggable="false"
                 style="left:${lx}%;top:${ly}%;width:${Z * 100}%;height:${Z * 100}%">`
            : '';
          return `<div class="zcard" data-i="${i}">
              <div class="zoombox">${tile}<span class="zmark">${i + 1}</span></div>
              <span class="coord"><b>${s.x}</b>, <b>${s.y}</b></span>
            </div>`;
        }).join('')}
      </div>
    </div>`;
  d.innerHTML = html;

  // 지역 전환
  d.querySelectorAll('.zchip').forEach((b) =>
    b.onclick = () => renderDetail(t, +b.dataset.map));

  // 마커 ↔ 확대카드 연동
  const marks = [...d.querySelectorAll('.mark')];
  const cards = [...d.querySelectorAll('.zcard')];
  const hot = (i) => {
    marks.forEach((m) => m.classList.toggle('hot', +m.dataset.i === i));
    cards.forEach((c) => c.classList.toggle('hot', +c.dataset.i === i));
  };
  cards.forEach((c) => {
    c.onmouseenter = () => hot(+c.dataset.i);
    c.onmouseleave = () => hot(-1);
  });
  marks.forEach((m) => {
    m.onmouseenter = () => hot(+m.dataset.i);
    m.onmouseleave = () => hot(-1);
    m.onclick = () => {
      cards[+m.dataset.i]?.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
      hot(+m.dataset.i);
    };
  });
}

init();
