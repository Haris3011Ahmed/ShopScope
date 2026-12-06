(() => {
  const APPEARANCE_KEY = 'shopscope2-appearance';

  function readAppearance() {
    const defaults = {
      mode: 'light',
      canvas: 'current-glass',
      canvasBrightness: 1.12,
      typography: 'grotesk-standard',
      animationsEnabled: true
    };
    try {
      const stored = JSON.parse(localStorage.getItem(APPEARANCE_KEY) || 'null');
      const state = stored && (stored.state || stored);
      return state ? { ...defaults, ...state } : defaults;
    } catch (_) {
      return defaults;
    }
  }

  function applyAppearance(state) {
    const root = document.documentElement;
    root.dataset.mode = state.mode === 'dark' ? 'dark' : 'light';
    root.dataset.canvas = state.canvas || 'current-glass';
    root.dataset.type = state.typography || 'grotesk-standard';
    root.dataset.animations = state.animationsEnabled === false ? 'off' : 'on';

    // The page-wide canvas is explicitly marked in the shared shell.
    // Preview canvases keep the individual canvas IDs assigned by their cards.
    document.querySelectorAll('[data-global-canvas]').forEach((canvas) => {
      canvas.dataset.canvas = state.canvas || 'current-glass';
      const brightness = Number(state.canvasBrightness);
      canvas.style.filter = `brightness(${Number.isFinite(brightness) ? brightness : 1.12})`;
    });
  }

  const appearance = readAppearance();
  applyAppearance(appearance);

  // Appearance controls dispatch this event after a setting changes.
  window.addEventListener('shopscope:appearance-change', (event) => {
    if (event.detail) applyAppearance(event.detail);
  });

  const toggle = document.getElementById('sidebar-toggle');
  const sidebar = document.getElementById('sidebar');
  if (toggle && sidebar) {
    try {
      const savedUi = JSON.parse(localStorage.getItem('shopscope2-ui') || 'null');
      const collapsed = Boolean(savedUi && (savedUi.state || savedUi).sidebarCollapsed);
      sidebar.classList.toggle('collapsed', collapsed);
      toggle.textContent = collapsed ? '»' : '«';
    } catch (_) {}
    toggle.addEventListener('click', () => {
      sidebar.classList.toggle('collapsed');
      const collapsed = sidebar.classList.contains('collapsed');
      toggle.textContent = collapsed ? '»' : '«';
      try {
        localStorage.setItem('shopscope2-ui', JSON.stringify({
          state: { sidebarCollapsed: collapsed },
          version: 0
        }));
      } catch (_) {}
    });
  }
})();
