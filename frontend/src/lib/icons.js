const svg = (d) =>
  `<svg class="nav-ico" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;

export const icons = {
  home: svg('<path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/>'),
  people: svg('<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>'),
  groups: svg('<path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5"/><path d="M2 12l10 5 10-5"/>'),
  msgs: svg('<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>'),
  circles: svg('<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>'),
  teach: svg('<path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/>'),
  subs: svg('<rect x="2" y="5" width="20" height="14" rx="2"/><line x1="2" y1="10" x2="22" y2="10"/>'),
  me: svg('<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>'),
  notifs: svg('<path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/>'),
  set: svg('<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.6.84 1 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>'),
  admin: svg('<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>'),
  menu: svg('<line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="12" x2="21" y2="12"/><line x1="3" y1="18" x2="21" y2="18"/>'),
  theme: svg('<circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="m6.34 17.66-1.41 1.41"/><path d="m19.07 4.93-1.41 1.41"/>'),
  share: svg('<circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><line x1="8.59" y1="13.51" x2="15.42" y2="17.49"/><line x1="15.41" y1="6.51" x2="8.59" y2="10.49"/>'),
};

export const illustrations = {
  gift: `<svg width="64" height="64" viewBox="0 0 64 64" fill="none" aria-hidden="true">
    <rect x="6" y="6" width="52" height="52" rx="16" fill="var(--pale)"/>
    <rect x="18" y="28" width="28" height="20" rx="4" fill="var(--card)" stroke="var(--p)" stroke-width="2"/>
    <rect x="15" y="22" width="34" height="7" rx="3" fill="var(--p)"/>
    <line x1="32" y1="22" x2="32" y2="48" stroke="var(--p)" stroke-width="2"/>
    <path d="M32 22c-3.5 0-6.5-2.2-6.5-4.8S28 13 30.5 15.5L32 17l1.5-1.5C36 13 38.5 14.6 38.5 17.2S35.5 22 32 22z" fill="var(--pale)" stroke="var(--p)" stroke-width="2"/>
  </svg>`,
  work: `<svg width="64" height="64" viewBox="0 0 64 64" fill="none" aria-hidden="true">
    <rect x="6" y="6" width="52" height="52" rx="16" fill="var(--pale)"/>
    <path d="M22 16h14l10 10v22a3 3 0 0 1-3 3H22a3 3 0 0 1-3-3V19a3 3 0 0 1 3-3z" fill="var(--card)" stroke="var(--p)" stroke-width="2"/>
    <path d="M36 16v10h10" stroke="var(--p)" stroke-width="2" stroke-linejoin="round"/>
    <line x1="25" y1="33" x2="39" y2="33" stroke="var(--p)" stroke-width="2" stroke-linecap="round"/>
    <line x1="25" y1="40" x2="35" y2="40" stroke="var(--p)" stroke-width="2" stroke-linecap="round"/>
  </svg>`,
  campus: `<svg viewBox="0 0 200 68" fill="none" aria-hidden="true" style="width:100%;height:auto;display:block">
    <path d="M10 60h180" stroke="var(--line)" stroke-width="2" stroke-linecap="round"/>
    <rect x="52" y="28" width="96" height="32" rx="4" fill="var(--card)" stroke="var(--line)" stroke-width="1.5"/>
    <path d="M46 28l54-16 54 16H46z" fill="var(--pale)" stroke="var(--p)" stroke-width="1.5" stroke-linejoin="round"/>
    <rect x="91" y="42" width="18" height="18" rx="3" fill="var(--p)"/>
    <rect x="64" y="36" width="14" height="12" rx="2" fill="var(--pale)"/>
    <rect x="122" y="36" width="14" height="12" rx="2" fill="var(--pale)"/>
    <circle cx="28" cy="44" r="10" fill="var(--pale)" stroke="var(--p)" stroke-width="1.5"/>
    <line x1="28" y1="48" x2="28" y2="60" stroke="var(--p)" stroke-width="2"/>
    <circle cx="172" cy="46" r="8" fill="var(--pale)" stroke="var(--p)" stroke-width="1.5"/>
    <line x1="172" y1="50" x2="172" y2="60" stroke="var(--p)" stroke-width="2"/>
  </svg>`,
};
