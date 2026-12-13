const THEME_KEY = 'campanio_theme';

export const store = {
  me: null,
  tab: 'home',
  routeParams: {},
  activeGroupId: null,
  activeChatId: null,
  adminPending: 0,
  peopleFilter: { q: '', interest: '', year: '', level: '', looking_for: '', limit: 20, offset: 0 },
  adminUserFilter: { q: '', limit: 20, offset: 0 },
  auditOffset: 0,
  dismissedRecs: new Set(),
  regDraft: {},
  regStep: 0,
  loginMode: 'user',
  rateDraft: { to: null, stars: 0 },
  theme: localStorage.getItem(THEME_KEY) || 'system',
};

export function applyTheme(theme) {
  store.theme = theme;
  localStorage.setItem(THEME_KEY, theme);
  if (theme === 'system') {
    document.documentElement.removeAttribute('data-theme');
  } else {
    document.documentElement.setAttribute('data-theme', theme);
  }
}

export function cycleTheme() {
  const order = ['system', 'light', 'dark'];
  const next = order[(order.indexOf(store.theme) + 1) % order.length];
  applyTheme(next);
  return next;
}
