(() => {
  // Only light/dark is a personal choice now; canvas and typography use the house defaults.
  const APPEARANCE_KEY = 'shopscope2-appearance';
  const root = document.documentElement;

  function savedMode() {
    try {
      const stored = JSON.parse(localStorage.getItem(APPEARANCE_KEY) || 'null');
      const state = stored && (stored.state || stored);
      return state && state.mode === 'dark' ? 'dark' : 'light';
    } catch (_) {
      return 'light';
    }
  }

  function applyMode(mode) {
    root.dataset.mode = mode;
    root.dataset.canvas = 'current-glass';
    root.dataset.type = 'grotesk-standard';
    root.dataset.animations = 'on';
    document.querySelectorAll('[data-global-canvas]').forEach((canvas) => {
      canvas.dataset.canvas = 'current-glass';
      canvas.style.filter = 'brightness(1.12)';
    });
    const toggle = document.getElementById('theme-switch');
    if (toggle) toggle.checked = mode === 'dark';
  }

  applyMode(savedMode());
  const themeSwitch = document.getElementById('theme-switch');
  if (themeSwitch) {
    themeSwitch.addEventListener('change', () => {
      const mode = themeSwitch.checked ? 'dark' : 'light';
      try { localStorage.setItem(APPEARANCE_KEY, JSON.stringify({ state: { mode }, version: 1 })); } catch (_) {}
      applyMode(mode);
      window.dispatchEvent(new CustomEvent('shopscope:mode-change', { detail: { mode } }));
    });
  }

  const toggle = document.getElementById('sidebar-toggle');
  const sidebar = document.getElementById('sidebar');
  if (toggle && sidebar) {
    const setLabel = (collapsed) => {
      toggle.setAttribute('aria-label', collapsed ? 'Expand sidebar' : 'Collapse sidebar');
      toggle.title = collapsed ? 'Expand sidebar' : 'Collapse sidebar';
    };
    try {
      const savedUi = JSON.parse(localStorage.getItem('shopscope2-ui') || 'null');
      const collapsed = Boolean(savedUi && (savedUi.state || savedUi).sidebarCollapsed);
      sidebar.classList.toggle('collapsed', collapsed);
      setLabel(collapsed);
    } catch (_) {}
    toggle.addEventListener('click', () => {
      sidebar.classList.toggle('collapsed');
      const collapsed = sidebar.classList.contains('collapsed');
      setLabel(collapsed);
      try {
        localStorage.setItem('shopscope2-ui', JSON.stringify({ state: { sidebarCollapsed: collapsed }, version: 0 }));
      } catch (_) {}
    });
  }

  // Confirm before destructive buttons marked with data-confirm (instead of inline onsubmit handlers).
  document.addEventListener('submit', (event) => {
    const message = event.target.dataset && event.target.dataset.confirm;
    if (message && !window.confirm(message)) event.preventDefault();
  });
})();
