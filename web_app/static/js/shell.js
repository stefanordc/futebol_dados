/* Futebol em Dados — Shell de navegação */
(() => {
  'use strict';
  if (window.__dfShell) return;
  window.__dfShell = true;

  const links = [
    ['Talentos', '/', 'spark'],
    ['Rankings', '/rankings', 'list'],
    ['Gols', '/gols', 'target'],
    ['Dados Físicos', '/fisico', 'pulse'],
    ['Comparar', '/comparar', 'compare'],
    ['Jogos', '/jogos', 'calendar'],
    ['Campeonatos', '/campeonatos', 'trophy'],
    ['Clubes', '/clubes', 'shield'],
    ['Jogadores', '/jogadores', 'users'],
    ['Técnicos', '/tecnicos', 'coach'],
    ['Estatísticas', '/estatisticas', 'chart'],
    ['Rankings', '/ranking', 'podium'],
  ];

  const strokes = {
    spark: '<path d="M12 2l2.4 6.6L21 11l-6.6 2.4L12 20l-2.4-6.6L3 11l6.6-2.4L12 2z"/>',
    list: '<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>',
    target: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5"/>',
    pulse: '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
    compare: '<path d="M16 3h5v5M8 21H3v-5M21 3l-7 7M3 21l7-7"/>',
    trophy: '<path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0V4ZM7 6H4v2a4 4 0 0 0 4 4M17 6h3v2a4 4 0 0 1-4 4"/>',
    calendar: '<rect x="3" y="4" width="18" height="17" rx="2"/><path d="M8 2v4M16 2v4M3 10h18M8 14h.01M12 14h.01M16 14h.01M8 18h.01M12 18h.01"/>',
    shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z"/>',
    users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>',
    coach: '<rect x="8" y="2" width="8" height="4" rx="1"/><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/><path d="M9 12h6M9 16h4"/>',
    chart: '<path d="M3 3v18h18M7 16l4-4 3 2 6-7"/>',
    podium: '<path d="M8 21V11H3v10h5ZM15 21V5H9v16h6ZM21 21v-7h-5v7h5Z"/>',
    refresh: '<path d="M21 12a9 9 0 1 1-2.64-6.36L21 8"/><path d="M21 3v5h-5"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4M2 12h2m16 0h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    moon: '<path d="M20.9 13a9 9 0 0 1-9.9-9.9A9 9 0 1 0 20.9 13Z"/>',
    pin: '<path d="m16 3 5 5-3 1-3 3-1 8-2-2-3-3-4 6M7 7l4 4"/>',
    menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/>',
    info: '<circle cx="12" cy="12" r="10"/><path d="M12 11v6M12 7h.01"/>',
    arrow: '<path d="M5 12h14M12 5l7 7-7 7"/>',
    x: '<path d="M18 6 6 18M6 6l12 12"/>',
  };

  function icon(name, size = 20) {
    return `<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${strokes[name] || strokes.info}</svg>`;
  }

  const get = (k, fb = '') => { try { return localStorage.getItem(k) ?? fb; } catch { return fb; } };
  const set = (k, v) => { try { localStorage.setItem(k, v); } catch {} };
  const theme = () => document.documentElement.getAttribute('data-theme') || 'dark';

  function changeTheme(value) {
    document.documentElement.setAttribute('data-theme', value);
    set('df_theme', value);
    const btn = document.getElementById('df-theme-btn');
    if (btn) {
      btn.innerHTML = icon(value === 'dark' ? 'sun' : 'moon');
      btn.title = value === 'dark' ? 'Usar tema claro' : 'Usar tema escuro';
      btn.setAttribute('aria-label', btn.title);
    }
    document.dispatchEvent(new CustomEvent('df:theme', { detail: { theme: value } }));
  }

  const path = location.pathname;
  const active =
    path === '/' ? '/' :
    path.startsWith('/jogadores') || path.startsWith('/jogador/') ? '/jogadores' :
    path.startsWith('/tecnico') ? '/tecnicos' :
    path === '/ranking' || path.startsWith('/ranking/') ? '/ranking' :
    path.startsWith('/rankings') ? '/rankings' :
    path.startsWith('/gols') ? '/gols' :
    path.startsWith('/fisico') ? '/fisico' :
    path.startsWith('/comparar') ? '/comparar' :
    path.startsWith('/jogos') || path.startsWith('/jogo/') ? '/jogos' :
    path.startsWith('/campeonatos') || path.startsWith('/liga/') ? '/campeonatos' :
    path.startsWith('/clube') ? '/clubes' :
    path.startsWith('/estatisticas') ? '/estatisticas' : '/';

  const subtitles = {
    '/': 'Scouting, desempenho e projeção de carreira por pares na mesma idade (±1 ano)',
    '/rankings': 'Todas as métricas coletivas e individuais em formato de ranking (20 linhas/página)',
    '/gols': 'Análise minuciosa de todos os gols (pênaltis, assistência, cabeça, bola parada · mín. 5 gols)',
    '/fisico': 'Correlação corrida × vitória, sprints coletivos e zonas de velocidade individual',
    '/comparar': 'Comparação lado a lado de percentis e projeção',
    '/jogos': 'Central de partidas e raio-X por jogo',
    '/campeonatos': 'Competições, divisões e classificação',
    '/clubes': 'Clubes, elencos e aproveitamento de jovens talentos',
    '/jogadores': 'Catálogo completo de atletas por nome, nacionalidade, posição, clube atual ou passagem',
    '/tecnicos': 'Catálogo completo de treinadores, aproveitamento e histórico de clubes',
    '/estatisticas': 'Laboratório de estatísticas de atletas, clubes e técnicos',
    '/ranking': 'Rankings completos de Clubes, Jogadores e Técnicos por temporada ou ano (50 linhas/página)',
  };
  const activeTitle = path.startsWith('/jogador/') ? 'Perfil & Dossiê do Jogador' :
    path.startsWith('/tecnico/') ? 'Perfil & Carreira do Técnico' :
    path.startsWith('/jogo/') ? 'Raio-X da Partida' :
    path.startsWith('/liga/') ? 'Campeonato' :
    path.startsWith('/clube/') ? 'Perfil do Clube' :
    (links.find(x => x[1] === active)?.[0] || 'Talentos');

  const sideMount = document.getElementById('df-sidebar-mount');
  const topMount = document.getElementById('df-topbar-mount');
  if (!sideMount || !topMount) return;

  sideMount.innerHTML = `
    <div class="df-mobile-backdrop" id="df-backdrop" hidden></div>
    <aside class="df-sidebar-nav" id="df-sidebar" aria-label="Navegação principal">
      <a href="/" class="df-brand" aria-label="Futebol em Dados — início">
        <img class="df-brand-logo" src="/static/img/logo-mark.png?v=fd-v5" alt="Futebol em Dados" width="42" height="42" data-df-improved="1">
        <span class="df-brand-label">FUTEBOL<span>EM DADOS</span></span>
      </a>
      <div class="df-side-caption">SCOUTING & DADOS</div>
      <nav class="df-nav-list" aria-label="Páginas">
        ${links.map(([label, href, glyph]) =>
          `<a href="${href}" class="df-nav-item ${active === href ? 'active' : ''}" title="${label}" ${active === href ? 'aria-current="page"' : ''}>${icon(glyph, 22)}<span class="df-nav-name">${label}</span></a>`
        ).join('')}
      </nav>
      <div class="df-sidebar-bottom">
        <button id="df-pin" class="df-nav-item df-pin-btn" type="button" title="Fixar menu" aria-pressed="false">${icon('pin', 20)}<span class="df-nav-name">Fixar menu</span></button>
        <div class="df-product-note">FUTEBOL EM DADOS</div>
      </div>
    </aside>`;

  topMount.className = 'df-topbar';
  topMount.innerHTML = `
    <div class="df-topbar-left">
      <button class="df-icon-button df-hamburger" id="df-menu" type="button" aria-label="Abrir menu" aria-expanded="false">${icon('menu')}</button>
      <div class="df-topbar-heading">
        <div class="df-topbar-page">${activeTitle}</div>
        <div class="df-topbar-subtitle">${subtitles[active] || 'Análise de desempenho e jovens talentos'}</div>
      </div>
    </div>
    <div class="df-topbar-actions">
      <div class="sm-search-wrap">
        <label class="df-global-search">
          ${icon('search', 18)}
          <input id="sm-global-search" type="search" placeholder="Buscar atleta ou clube..." autocomplete="off" aria-label="Buscar atleta ou clube">
          <span class="df-keyboard-shortcut">Ctrl K</span>
        </label>
        <div id="sm-search-dropdown" class="sm-search-dropdown" hidden></div>
      </div>
      <button class="df-icon-button" id="sm-refresh-bq" type="button" title="Atualizar dados" aria-label="Atualizar dados">${icon('refresh', 18)}</button>
      <button class="df-icon-button" id="df-theme-btn" type="button" title="Alternar tema" aria-label="Alternar tema">${icon(theme() === 'dark' ? 'sun' : 'moon')}</button>
    </div>`;

  const side = document.getElementById('df-sidebar');
  const menuBtn = document.getElementById('df-menu');
  const backdrop = document.getElementById('df-backdrop');
  const pinBtn = document.getElementById('df-pin');
  const fixed = get('df_sidebar_pinned') === 'true';

  function syncPin(pinned) {
    document.body.classList.toggle('df-pinned', pinned);
    pinBtn.setAttribute('aria-pressed', String(pinned));
    pinBtn.title = pinned ? 'Desafixar menu' : 'Fixar menu';
    pinBtn.querySelector('.df-nav-name').textContent = pinned ? 'Desafixar menu' : 'Fixar menu';
  }
  syncPin(fixed);
  pinBtn.addEventListener('click', () => {
    const next = !document.body.classList.contains('df-pinned');
    syncPin(next);
    set('df_sidebar_pinned', String(next));
  });

  let hoverTimeout;
  side.addEventListener('mouseenter', () => { clearTimeout(hoverTimeout); if (window.innerWidth >= 768) side.classList.add('df-hovered'); });
  side.addEventListener('mouseleave', () => { clearTimeout(hoverTimeout); hoverTimeout = setTimeout(() => side.classList.remove('df-hovered'), 210); });

  function toggleDrawer(force) {
    const open = typeof force === 'boolean' ? force : !side.classList.contains('df-mobile-open');
    side.classList.toggle('df-mobile-open', open);
    backdrop.hidden = !open;
    menuBtn.setAttribute('aria-expanded', String(open));
    document.body.classList.toggle('df-drawer-open', open);
  }
  menuBtn.addEventListener('click', () => toggleDrawer());
  backdrop.addEventListener('click', () => toggleDrawer(false));

  document.getElementById('df-theme-btn').addEventListener('click', () => changeTheme(theme() === 'dark' ? 'light' : 'dark'));

  // Botão para limpar cache do BigQuery e recarregar
  const refreshBtn = document.getElementById('sm-refresh-bq');
  refreshBtn.addEventListener('click', async () => {
    refreshBtn.classList.add('sm-spin');
    try {
      await fetch('/api/cache/limpar', { method: 'POST' });
      window.DF.toast('Cache atualizado! Recarregando dados…');
      setTimeout(() => location.reload(), 350);
    } catch {
      refreshBtn.classList.remove('sm-spin');
      window.DF.toast('Não foi possível limpar o cache.');
    }
  });

  // Busca global rápida de atletas com foto + escudo
  const searchInput = document.getElementById('sm-global-search');
  const dropdown = document.getElementById('sm-search-dropdown');
  let searchTimer;
  searchInput.addEventListener('input', () => {
    clearTimeout(searchTimer);
    const q = searchInput.value.trim();
    if (q.length < 2) { dropdown.hidden = true; return; }
    searchTimer = setTimeout(async () => {
      try {
        const res = await fetch(`/api/atletas/buscar?q=${encodeURIComponent(q)}&limite=8`);
        const data = await res.json();
        const itens = data.itens || [];
        if (!itens.length) {
          dropdown.innerHTML = '<div class="sm-search-empty">Nenhum atleta encontrado.</div>';
        } else {
          dropdown.innerHTML = itens.map(a => `
            <a class="sm-search-row" href="/jogador/${a.id_jogador}">
              <img class="sm-avatar sm-avatar-sm" src="${a.url_foto || ''}" alt="${window.DF.escape(a.nome_jogador)}">
              <div class="sm-search-info">
                <strong>${window.DF.escape(a.nome_jogador)}</strong>
                <span><img class="sm-crest sm-crest-xs" src="${a.url_escudo || ''}" alt="${window.DF.escape(a.clube || '')}"> ${window.DF.escape(a.clube || '')} · ${window.DF.escape(a.posicao || '')}${a.idade != null ? ` · ${Math.floor(a.idade)}a` : ''}</span>
              </div>
              <span class="sm-search-pot">Pot ${a.potencial}</span>
            </a>`).join('');
        }
        dropdown.hidden = false;
      } catch {
        dropdown.hidden = true;
      }
    }, 220);
  });

  document.addEventListener('click', ev => {
    if (!ev.target.closest('.sm-search-wrap')) dropdown.hidden = true;
  });

  window.addEventListener('keydown', ev => {
    const tag = document.activeElement?.tagName;
    const editable = ['INPUT', 'SELECT', 'TEXTAREA'].includes(tag) || document.activeElement?.isContentEditable;
    if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === 'k') {
      ev.preventDefault(); searchInput.focus(); searchInput.select();
    } else if (ev.key === '/' && !editable && !ev.ctrlKey && !ev.metaKey && !ev.altKey) {
      ev.preventDefault(); searchInput.focus();
    } else if (ev.key === 'Escape') {
      dropdown.hidden = true;
      if (side.classList.contains('df-mobile-open')) toggleDrawer(false);
    }
  });

  // Fallback automático elegante para fotos de atletas e escudos de clubes
  function enhanceImages(node) {
    const images = node.querySelectorAll ? node.querySelectorAll('img:not([data-df-improved])') : [];
    images.forEach(img => {
      img.dataset.dfImproved = '1';
      img.loading = img.loading || 'lazy';
      img.referrerPolicy = 'no-referrer';
      const applyFallback = () => {
        if (!img.isConnected || img.dataset.dfError) return;
        img.dataset.dfError = '1';
        const alt = (img.getAttribute('alt') || 'FD').trim();
        const label = alt.split(/\s+/).slice(0, 2).map(x => x[0] || '').join('').toUpperCase().slice(0, 2) || 'FD';
        const span = document.createElement('span');
        const isAvatar = img.classList.contains('sm-avatar');
        const cls = [...img.classList].filter(c => c.startsWith('sm-avatar-') || c.startsWith('sm-crest-')).join(' ');
        span.className = `df-img-fallback ${isAvatar ? 'sm-fb-avatar' : 'sm-fb-crest'} ${cls}`;
        span.textContent = label;
        span.setAttribute('role', 'img');
        span.setAttribute('aria-label', alt);
        img.replaceWith(span);
      };
      if (!img.getAttribute('src')) {
        applyFallback();
      } else {
        let retried = false;
        img.addEventListener('error', () => {
          if (!retried && img.isConnected) {
            retried = true;
            const orig = img.getAttribute('src');
            setTimeout(() => {
              if (img.isConnected && !img.dataset.dfError) {
                img.src = orig + (orig.includes('?') ? '&' : '?') + 'r=1';
              }
            }, 650);
          } else {
            applyFallback();
          }
        });
      }
    });
  }

  enhanceImages(document);
  let scheduled = false;
  const main = document.getElementById('main-content') || document.body;
  new MutationObserver(() => {
    if (scheduled) return;
    scheduled = true;
    requestAnimationFrame(() => { scheduled = false; enhanceImages(document); });
  }).observe(main, { childList: true, subtree: true });

  window.DF = {
    icon,
    changeTheme,
    escape: v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])),
    toast(message) {
      const root = document.getElementById('df-toast');
      if (!root) return;
      const item = document.createElement('div');
      item.className = 'df-toast';
      item.textContent = String(message);
      root.appendChild(item);
      setTimeout(() => item.remove(), 4000);
    },
  };
})();
