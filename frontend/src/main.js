import './styles/tokens.css';
import './styles/base.css';
import './styles/components.css';
import './styles/pages.css';

import { esc, toIntId } from './lib/escape.js';
import { formatDate } from './lib/format.js';
import { icons, illustrations } from './lib/icons.js';
import { isAdmin } from './lib/rbac.js';
import { passwordChecks, passwordMeterHtml, unsafeHint } from './lib/safety.js';
import { api, setUnauthorizedHandler } from './services/api.js';
import { applyTheme, cycleTheme, store } from './state/store.js';
import { skeletonCards } from './ui/components/card.js';
import { confirmAction } from './ui/components/confirm.js';
import { closeModal, openModal, runConfirmCallback, setActiveStream } from './ui/components/modal.js';
import { starBtns, starsHtml } from './ui/components/rating.js';
import { showToast } from './ui/components/toast.js';
import { renderAdmin } from './ui/pages/admin.js';
import { renderAuth } from './ui/pages/auth.js';
import { renderCircles } from './ui/pages/circles.js';
import { renderGroups } from './ui/pages/groups.js';
import { renderHome } from './ui/pages/home.js';
import { renderMessages } from './ui/pages/messages.js';
import { notifDeepLink, renderNotifications } from './ui/pages/notifications.js';
import { renderPeople, renderPeopleGrid, renderPublicProfile } from './ui/pages/people.js';
import { renderProfile } from './ui/pages/profile.js';
import { renderSettings } from './ui/pages/settings.js';
import { renderSubscriptions } from './ui/pages/subscriptions.js';
import { renderTeach } from './ui/pages/teach.js';

const $ = (id) => document.getElementById(id);
let pollTimer = null;
let searchTimer = null;

applyTheme(store.theme);

function adm() {
  return isAdmin(store.me);
}

function showAuth(step = 0) {
  stopPolling();
  $('auth').hidden = false;
  $('app').hidden = true;
  $('auth').innerHTML = renderAuth(step);
}

function closeMobileNav() {
  const nav = $('nav');
  const bd = $('navBackdrop');
  if (nav) nav.classList.remove('open');
  if (bd) bd.hidden = true;
}

function renderNav() {
  const me = store.me;
  if (!me) return;
  const unread = me.unread_notifications || 0;
  const T = adm()
    ? [
        ['admin', 'Admin' + (store.adminPending ? ` (${store.adminPending})` : '')],
        ['groups', 'Groups'],
        ['notifs', 'Notifications' + (unread ? ` (${unread})` : '')],
        ['set', 'Settings'],
      ]
    : [
        ['home', 'Home'],
        ['people', 'People'],
        ['groups', 'Groups'],
        ['msgs', 'Messages'],
        ['circles', 'Goal Circles'],
        ['teach', 'Teach Me'],
        ['subs', 'Subscriptions'],
        ['me', 'My Profile'],
        ['notifs', 'Notifications' + (unread ? ` (${unread})` : '')],
        ['set', 'Settings'],
      ];
  $('nav').innerHTML =
    T.map(
      ([k, label]) =>
        `<button type="button" class="${store.tab === k ? 'on' : ''}" data-a="tab" data-v="${k}">${icons[k] || ''}<span>${label}</span></button>`
    ).join('') + `<div class="nav-campus">${illustrations.campus}</div>`;
  const menuBtn = $('menuBtn');
  if (menuBtn) menuBtn.innerHTML = icons.menu;
  const themeBtn = $('themeBtn');
  if (themeBtn) themeBtn.innerHTML = icons.theme;
  const bell = $('notifBell');
  if (bell) bell.innerHTML = `${icons.notifs}${unread ? `<span>${unread}</span>` : ''}`;
}

function parseHash() {
  const raw = (location.hash || '#/home').slice(1);
  const [pathPart, queryPart] = raw.split('?');
  const segs = pathPart.split('/').filter(Boolean);
  const q = new URLSearchParams(queryPart || '');
  return { segs, q };
}

function applyHashToStore() {
  const { segs, q } = parseHash();
  const root = segs[0] || 'home';
  store.routeParams = {};
  if (root === 'profile' && segs[1]) {
    store.tab = 'publicProfile';
    store.routeParams.username = segs[1];
    return;
  }
  if (root === 'groups' && segs[1]) {
    store.tab = 'groups';
    store.routeParams.id = segs[1];
    return;
  }
  if (root === 'people') {
    if (q.has('interest')) store.peopleFilter.interest = q.get('interest') || '';
    if (q.has('year')) store.peopleFilter.year = q.get('year') || '';
    if (q.has('level')) store.peopleFilter.level = q.get('level') || '';
  }
  const valid = new Set(['home', 'people', 'groups', 'msgs', 'circles', 'teach', 'subs', 'me', 'notifs', 'set', 'admin']);
  store.tab = valid.has(root) ? root : '404';
}

async function renderView() {
  const me = store.me;
  if (!me) return;
  $('who').textContent = me.name + (adm() ? ' (Admin)' : '');
  if (adm()) {
    try {
      const s = await api.adminSummary();
      store.adminPending = s.total_pending || 0;
    } catch {
      // ignore
    }
  }
  if (adm() && !['admin', 'groups', 'notifs', 'set'].includes(store.tab)) {
    store.tab = 'admin';
    location.hash = '#/admin';
  } else if (store.tab === 'admin' && !adm()) {
    store.tab = 'home';
    location.hash = '#/home';
  }
  renderNav();
  const viewEl = $('view');
  viewEl.innerHTML = skeletonCards(2);

  const views = {
    home: renderHome,
    people: renderPeople,
    groups: renderGroups,
    msgs: renderMessages,
    circles: renderCircles,
    teach: renderTeach,
    subs: renderSubscriptions,
    me: renderProfile,
    notifs: renderNotifications,
    set: renderSettings,
    admin: renderAdmin,
    publicProfile: () => renderPublicProfile(store.routeParams.username),
    404: async () =>
      '<div class="card"><h2>Page not found</h2><p class="mut">That page does not exist.</p><a class="b s" href="#/home">Go Home</a></div>',
  };

  try {
    viewEl.innerHTML = await (views[store.tab] || views[404])();
    if (store.tab === 'msgs') {
      const th = $('msgThread');
      if (th) th.scrollTop = th.scrollHeight;
    }
  } catch (err) {
    viewEl.innerHTML = `<div class="card"><div class="err">${esc(err.message)}</div></div>`;
  }
}

function stopPolling() {
  if (pollTimer) {
    clearInterval(pollTimer);
    pollTimer = null;
  }
}

function startPolling() {
  stopPolling();
  pollTimer = setInterval(async () => {
    if (!store.me || document.hidden) return;
    try {
      const n = await api.getNotifications({ limit: 1, offset: 0 });
      store.me.unread_notifications = n.unread || 0;
      if (adm() && !['admin', 'groups', 'notifs', 'set'].includes(store.tab)) {
    store.tab = 'admin';
    location.hash = '#/admin';
  } else if (store.tab === 'admin' && !adm()) {
    store.tab = 'home';
    location.hash = '#/home';
  }
  renderNav();
      if (store.tab === 'msgs' && store.activeChatId) {
        await renderView();
      }
    } catch {
      // handled by global unauthorized handler if 401
    }
  }, 12000);
}

setUnauthorizedHandler(() => {
  if (store.me) {
    store.me = null;
    showToast('Session expired. Please log in again.', 'err');
    showAuth(0);
  }
});

async function refreshPeopleGridOnly() {
  const host = $('peopleResults');
  if (!host) return renderView();
  const F = store.peopleFilter;
  try {
    const data = await api.getPeople({
      q: F.q,
      interest: F.interest,
      year: F.year,
      level: F.level,
      looking_for: F.looking_for,
      limit: F.limit,
      offset: F.offset,
    });
    host.innerHTML = renderPeopleGrid(data.items || [], data.total || 0, F);
  } catch (err) {
    showToast(err.message, 'err');
  }
}

const actions = {
  async out() {
    try {
      await api.logout();
    } catch {
      // ignore
    }
    store.me = null;
    showAuth(0);
    return 1;
  },
  tab(el, v) {
    closeMobileNav();
    location.hash = `#/${v}`;
    return 1;
  },
  toggleNav() {
    const nav = $('nav');
    const bd = $('navBackdrop');
    if (!nav) return 1;
    const isOpen = nav.classList.toggle('open');
    if (bd) bd.hidden = !isOpen;
    return 1;
  },
  closeNav() {
    closeMobileNav();
    return 1;
  },
  theme() {
    const next = cycleTheme();
    showToast(`Theme: ${next}`, 'ok');
    return 1;
  },
  async notifDrop() {
    const dd = $('notifDropdown');
    if (!dd.hidden) {
      dd.hidden = true;
      return 1;
    }
    try {
      const data = await api.getNotifications({ limit: 8, offset: 0 });
      const items = data.items || [];
      dd.innerHTML = `<div class="row sp" style="margin-bottom:6px"><b>Notifications</b><a class="sm" href="#/notifs" data-a="closeDrop">View all</a></div>
        ${
          items
            .map(
              (n) =>
                `<div class="msg sm"><a href="${notifDeepLink(n.type)}" data-a="closeDrop">${esc(n.payload)}</a><div class="mut">${esc(formatDate(n.created_at))}</div></div>`
            )
            .join('') || '<div class="mut sm">No notifications yet.</div>'
        }`;
      dd.hidden = false;
    } catch (err) {
      showToast(err.message, 'err');
    }
    return 1;
  },
  closeDrop() {
    const dd = $('notifDropdown');
    if (dd) dd.hidden = true;
    return 1;
  },
  tl() {
    showAuth(0);
    return 1;
  },
  tr() {
    showAuth(1);
    return 1;
  },
  back1() {
    showAuth(1);
    return 1;
  },
  back2() {
    store.regDraft.p = $('p') ? $('p').value : store.regDraft.p;
    store.regDraft.p2 = $('p2') ? $('p2').value : store.regDraft.p2;
    store.regDraft.rulesOk = $('rulesOk') ? $('rulesOk').checked : store.regDraft.rulesOk;
    showAuth(2);
    return 1;
  },
  eye() {
    const p = $('p');
    if (p) p.type = p.type === 'password' ? 'text' : 'password';
    return 1;
  },
  async login() {
    const i = $('i').value.trim().toLowerCase();
    const p = $('p').value;
    const errEl = $('e');
    errEl.textContent = '';
    if (!i || !p) {
      errEl.textContent = 'Enter your ID and password.';
      return 1;
    }
    try {
      const res = await api.login({ username: i, password: p });
      store.me = res.user;
      $('auth').hidden = true;
      $('app').hidden = false;
      if (adm()) {
        location.hash = '#/admin';
      } else if (location.hash === '#/admin') {
        location.hash = '#/home';
      }
      applyHashToStore();
      if (store.tab === '404') location.hash = '#/home';
      startPolling();
      await renderView();
    } catch (err) {
      errEl.textContent = err.message;
    }
    return 1;
  },
  next1() {
    const errEl = $('e');
    const i = $('i').value.trim().toLowerCase();
    const n = $('n').value.trim().replace(/\s+/g, ' ');
    const d = $('d').value.trim();
    if (!/^[a-z0-9_]{4,20}$/.test(i)) {
      errEl.textContent = 'ID: 4-20 letters, numbers or _ .';
      return 1;
    }
    if (n.length < 2 || !d || unsafeHint(`${n} ${d}`)) {
      errEl.textContent = 'Enter a clean full name and department.';
      return 1;
    }
    Object.assign(store.regDraft, { i, n, d, y: $('y').value, lv: $('lv').value });
    showAuth(2);
    return 1;
  },
  next2() {
    const sk = store.regDraft.sk || [];
    const ac = store.regDraft.ac || [];
    if (sk.length + ac.length < 3) {
      $('e').textContent = 'Pick at least 3 skills or activities.';
      return 1;
    }
    showAuth(3);
    return 1;
  },
  chip(el, v) {
    const g = el.dataset.g;
    const arr = (store.regDraft[g] = store.regDraft[g] || []);
    const idx = arr.indexOf(v);
    if (idx < 0) arr.push(v);
    else arr.splice(idx, 1);
    showAuth(2);
    return 1;
  },
  addc(el) {
    const g = el.dataset.g;
    const input = $(g === 'sk' ? 'cs' : 'cx');
    const t = input.value.trim().replace(/\s+/g, ' ').slice(0, 40);
    if (!t) return 1;
    const hint = unsafeHint(t);
    if (hint) {
      $('e').textContent = hint;
      return 1;
    }
    const sel = (store.regDraft[g] = store.regDraft[g] || []);
    const cu = (store.regDraft['c' + g] = store.regDraft['c' + g] || []);
    if (!cu.some((x) => x.toLowerCase() === t.toLowerCase())) cu.push(t);
    if (!sel.includes(t)) sel.push(t);
    showAuth(2);
    return 1;
  },
  async reg() {
    const rg = store.regDraft;
    const p = $('p').value;
    const p2 = $('p2').value;
    const rulesOk = $('rulesOk').checked;
    const errEl = $('e');
    errEl.textContent = '';
    if (passwordChecks(p, rg.i, rg.n).some((x) => !x[1])) {
      errEl.textContent = 'Your password does not meet all the requirements below.';
      return 1;
    }
    if (p !== p2) {
      errEl.textContent = 'Passwords do not match.';
      return 1;
    }
    if (!rulesOk) {
      errEl.textContent = 'Please agree to the community & safety rules.';
      return 1;
    }
    try {
      await api.register({
        username: rg.i,
        name: rg.n,
        dept: rg.d,
        year: String(rg.y),
        level: rg.lv,
        password: p,
        skills: (rg.sk || []).slice(0, 20),
        interests: (rg.ac || []).slice(0, 20),
      });
      store.regDraft = {};
      showToast('Account created! You can now log in.', 'ok');
      showAuth(0);
    } catch (err) {
      errEl.textContent = err.message;
    }
    return 1;
  },
  dismissRec(_el, v) {
    const id = toIntId(v);
    if (id) store.dismissedRecs.add(id);
  },
  peoplePage(_el, v) {
    store.peopleFilter.offset = Math.max(0, Number(v) || 0);
  },
  admUserPage(_el, v) {
    store.adminUserFilter.offset = Math.max(0, Number(v) || 0);
  },
  auditPage(_el, v) {
    store.auditOffset = Math.max(0, Number(v) || 0);
  },
  async view(_el, v) {
    const id = toIntId(v);
    if (!id) return 1;
    try {
      const u = await api.getPerson(id);
      if (u.restricted) {
        openModal(
          `<h2>${esc(u.name)}</h2><p class="mut">@${esc(u.username)} — This profile is visible to connections only.</p><button type="button" class="b s" data-a="close">Close</button>`
        );
        return 1;
      }
      openModal(
        `<h2>${esc(u.name)}</h2>
        <div class="mut sm"><a href="#/profile/${esc(u.username)}" data-a="close">@${esc(u.username)}</a> · ${esc(u.dept || '')} · Year ${esc(u.year || '-')} · ${esc(u.level || '')}</div>
        <p>${starsHtml(u.rating)}</p>
        ${u.id !== store.me.id ? `<p><span class="tag g">⭐ ${u.match.pct}% match</span><br><span class="sm">${u.match.common.length ? 'You both like: ' + esc(u.match.common.join(', ')) : 'No overlap yet.'}</span></p>` : ''}
        <p>${u.bio_private ? '🔒 Bio is private' : esc(u.bio || '')}</p>
        <p class="sm"><b>Goals:</b> ${u.goals_private ? '🔒' : esc((u.goals || []).join(', ') || '-')}<br><b>Skills:</b> ${u.skills_private ? '🔒' : esc((u.skills || []).join(', ') || '-')}<br><b>Looking for:</b> ${esc((u.looking_for || []).join(', ') || '-')}</p>
        <h3>Highlights</h3>
        ${(u.highlights || []).map((h) => `<div class="msg"><span class="tag ${h.audience === 'all' ? 'g' : ''}">${h.audience === 'all' ? 'Public' : 'Connections only'}</span><div>${esc(h.body)}</div></div>`).join('') || '<div class="mut sm">No highlights visible.</div>'}
        <br>${u.id !== store.me.id && u.connected ? `<button type="button" class="b" data-a="rate" data-v="${u.id}">★ Rate this person</button> ` : ''}<button type="button" class="b s" data-a="close">Close</button>`
      );
    } catch (err) {
      showToast(err.message, 'err');
    }
    return 1;
  },
  async req(_el, v) {
    const id = toIntId(v);
    if (id) {
      await api.connect(id);
      showToast('Connection request sent.', 'ok');
    }
  },
  async acc(_el, v) {
    const id = toIntId(v);
    if (id) {
      await api.acceptConnect(id);
      showToast('Connection accepted!', 'ok');
    }
  },
  async dec(_el, v) {
    const id = toIntId(v);
    if (id) await api.declineConnect(id);
  },
  dis(_el, v) {
    const id = toIntId(v);
    if (id) confirmAction('Remove this connection?', async () => { await api.removeConnection(id); await renderView(); });
    return 1;
  },
  blk(_el, v) {
    const id = toIntId(v);
    if (id) confirmAction('Block this user? You will no longer see each other.', async () => { await api.blockUser(id); showToast('User blocked.', 'ok'); await renderView(); });
    return 1;
  },
  async unblk(_el, v) {
    const id = toIntId(v);
    if (id) await api.unblockUser(id);
  },
  rate(_el, v) {
    const id = toIntId(v);
    if (!id) return 1;
    store.rateDraft = { to: id, stars: 0 };
    openModal(
      `<h2>Rate peer</h2><p class="mut sm">Was this person helpful? You can rate each connection once every 2 weeks.</p>
      <div id="stars">${starBtns(0)}</div><div class="err" id="re" role="alert"></div>
      <button type="button" class="b" data-a="sendRate">Submit rating</button> <button type="button" class="b s" data-a="close">Cancel</button>`
    );
    return 1;
  },
  star(_el, v) {
    store.rateDraft.stars = Number(v) || 0;
    $('stars').innerHTML = starBtns(store.rateDraft.stars);
    return 1;
  },
  async sendRate() {
    if (!store.rateDraft.stars) {
      $('re').textContent = 'Tap a star to choose 1 to 5.';
      return 1;
    }
    try {
      await api.rateUser(store.rateDraft.to, store.rateDraft.stars);
      closeModal();
      showToast('Rating submitted!', 'ok');
      await renderView();
    } catch (err) {
      $('re').textContent = err.message;
    }
    return 1;
  },
  chat(_el, v) {
    store.activeChatId = toIntId(v);
  },
  async send() {
    const chat = store.activeChatId;
    const input = $('mt');
    const errEl = $('me2');
    const btn = $('sendBtn');
    const t = input ? input.value.trim() : '';
    if (!t || !chat) return 1;
    errEl.textContent = '';
    const hint = unsafeHint(t);
    if (hint) {
      errEl.textContent = hint;
      return 1;
    }
    if (btn) btn.disabled = true;
    try {
      await api.sendMessage(chat, { body: t });
      await renderView();
      setTimeout(() => { if ($('sendBtn')) $('sendBtn').disabled = false; }, 1500);
    } catch (err) {
      if (btn) btn.disabled = false;
      if (err.status === 409 && err.data && err.data.needs_confirm) {
        confirmAction(`${err.message} Send anyway?`, async () => {
          try {
            await api.sendMessage(chat, { body: t, confirm: true });
            await renderView();
          } catch (e2) {
            showToast(e2.message, 'err');
          }
        });
      } else {
        errEl.textContent = err.message;
      }
    }
    return 1;
  },
  async readAll() {
    await api.markNotificationsRead();
    store.me.unread_notifications = 0;
  },
  g(_el, v) {
    const id = toIntId(v);
    if (id) {
      store.activeGroupId = id;
      location.hash = `#/groups/${id}`;
    }
    return 1;
  },
  async join(_el, v) { const id = toIntId(v); if (id) await api.joinGroup(id); },
  async leave(_el, v) { const id = toIntId(v); if (id) await api.leaveGroup(id); },
  async post(_el, v) {
    const id = toIntId(v);
    const t = $('gp').value.trim();
    const errEl = $('ge');
    if (!id || !t) return 1;
    errEl.textContent = '';
    try {
      await api.createGroupPost(id, t);
      await renderView();
    } catch (err) {
      errEl.textContent = err.message;
    }
    return 1;
  },
  newg() {
    openModal(
      `<h2>${adm() ? 'Create a group' : 'Register a group'}</h2>
      <input id="gn" maxlength="60" placeholder="Name">
      <input id="gd" maxlength="200" placeholder="Description">
      <div class="err" id="gerr" role="alert"></div>
      ${adm() ? '<label class="sm"><input type="checkbox" id="go">Official (only admins can post)</label>' : '<input id="gw" maxlength="200" placeholder="Why should this group exist?">'}
      <button type="button" class="b" data-a="mkg">${adm() ? 'Create' : 'Submit for approval'}</button>`
    );
    return 1;
  },
  async mkg() {
    const n = $('gn').value.trim();
    const d = $('gd').value.trim();
    try {
      if (adm()) {
        const res = await api.createGroup({ name: n, description: d, official: $('go').checked });
        store.activeGroupId = res.id;
      } else {
        await api.createGroupRequest({ name: n, description: d, why: $('gw').value.trim() });
        showToast('Group request submitted for approval.', 'ok');
      }
      closeModal();
      location.hash = '#/groups';
    } catch (err) {
      $('gerr').textContent = err.message;
    }
    return 1;
  },
  newc() {
    openModal(
      `<h2>Create a Goal Circle</h2><input id="cg" maxlength="80" placeholder="Goal, e.g. Solve 100 DSA problems"><input id="cd" type="date"><div class="err" id="ce" role="alert"></div><button type="button" class="b" data-a="mkc">Create</button>`
    );
    return 1;
  },
  async mkc() {
    try {
      await api.createCircle({ title: $('cg').value.trim(), target_date: $('cd').value });
      closeModal();
      await renderView();
    } catch (err) {
      $('ce').textContent = err.message;
    }
    return 1;
  },
  async joinc(_el, v) { const id = toIntId(v); if (id) await api.joinCircle(id); },
  async cposts(_el, v) {
    const id = toIntId(v);
    if (!id) return 1;
    try {
      const res = await api.getCirclePosts(id, { limit: 50, offset: 0 });
      openModal(
        `<h2>Circle Discussion</h2>
        <div id="cpl">${(res.items || []).map((p) => `<div class="msg"><b>${esc(p.author_name)}</b>: ${esc(p.body)}</div>`).join('') || '<div class="mut sm">No posts yet.</div>'}</div>
        <textarea id="cpb" rows="2" maxlength="500" placeholder="Share progress with circle members…"></textarea>
        <div class="err" id="cpe" role="alert"></div>
        <button type="button" class="b" data-a="cpost" data-v="${id}">Post</button> <button type="button" class="b s" data-a="close">Close</button>`
      );
    } catch (err) {
      showToast(err.message, 'err');
    }
    return 1;
  },
  async cpost(_el, v) {
    const id = toIntId(v);
    if (!id) return 1;
    try {
      await api.createCirclePost(id, $('cpb').value.trim());
      const res = await api.getCirclePosts(id, { limit: 50, offset: 0 });
      $('cpl').innerHTML = (res.items || []).map((p) => `<div class="msg"><b>${esc(p.author_name)}</b>: ${esc(p.body)}</div>`).join('') || '<div class="mut sm">No posts yet.</div>';
      $('cpb').value = '';
      $('cpe').textContent = '';
    } catch (err) {
      $('cpe').textContent = err.message;
    }
    return 1;
  },
  async saveP() {
    const sp = (id) => $(id).value.split(',').map((x) => x.trim()).filter(Boolean).slice(0, 20);
    const errEl = $('pe');
    errEl.textContent = '';
    try {
      store.me = await api.patchMe({
        bio: $('bio').value.trim(),
        interests: sp('int'),
        goals: sp('gl'),
        skills: sp('sk'),
        looking_for: [...document.querySelectorAll('.lk:checked')].map((x) => x.value),
        profile_vis: $('vis').value,
        allow_requests: $('rq').checked,
      });
      showToast('Profile saved.', 'ok');
      await renderView();
    } catch (err) {
      errEl.textContent = err.message;
    }
    return 1;
  },
  async hl() {
    const errEl = $('he');
    errEl.textContent = '';
    try {
      await api.createHighlight({ body: $('ht').value.trim(), audience: $('ha').value });
      showToast('Highlight posted!', 'ok');
      await renderView();
    } catch (err) {
      errEl.textContent = err.message;
    }
    return 1;
  },
  async delh(_el, v) { const id = toIntId(v); if (id) await api.deleteHighlight(id); },
  async saveS() {
    store.me = await api.patchMe({
      who_can_message: $('wm').value,
      alias_mode: $('al').checked,
      hidden: $('hd').checked,
      bio_vis: $('fv_bio').value,
      goals_vis: $('fv_goals').value,
      skills_vis: $('fv_skills').value,
    });
    showToast('Privacy settings saved.', 'ok');
  },
  async panic() {
    await api.panic();
    store.me = null;
    showToast('Profile hidden and session locked.', 'ok');
    showAuth(0);
    return 1;
  },
  chpw() {
    openModal(
      `<h2>Change password</h2><input id="po" type="password" placeholder="Current password"><input id="pn" type="password" placeholder="New password"><div class="err" id="pw" role="alert"></div><button type="button" class="b" data-a="chpw2">Update</button>`
    );
    return 1;
  },
  async chpw2() {
    try {
      await api.changePassword({ current_password: $('po').value, new_password: $('pn').value });
      closeModal();
      showToast('Password updated.', 'ok');
    } catch (err) {
      $('pw').textContent = err.message;
    }
    return 1;
  },
  del() {
    openModal(
      `<h2>Delete account?</h2><p class="mut sm">This permanently removes your profile, connections and messages.</p><input id="dp" type="password" placeholder="Confirm with your password"><div class="err" id="de" role="alert"></div><button type="button" class="b" style="background:var(--red)" data-a="del2">Delete forever</button>`
    );
    return 1;
  },
  async del2() {
    try {
      await api.deleteMe($('dp').value);
      closeModal();
      store.me = null;
      showToast('Account deleted.', 'ok');
      showAuth(0);
    } catch (err) {
      $('de').textContent = err.message;
    }
    return 1;
  },
  tsearch() {
    const q = $('tq').value.trim();
    if (q) window.open('https://www.youtube.com/results?search_query=' + encodeURIComponent(q + ' tutorial'), '_blank', 'noopener');
    return 1;
  },
  tchip(_el, v) {
    window.open('https://www.youtube.com/results?search_query=' + encodeURIComponent(v + ' tutorial'), '_blank', 'noopener');
    return 1;
  },
  async call(el, v) {
    const nm = v === 'live' ? 'your connections' : el.dataset.name || 'peer';
    openModal(
      `<h2>${v === 'live' ? 'Go live' : 'Video call'} · ${esc(nm)}</h2><video id="cam" autoplay muted playsinline></video><p class="sm mut" id="cm">Starting camera…</p><p class="sm mut">Only accepted connections can join. Real-time two-way calling needs a WebRTC server (next build step).</p><button type="button" class="b s" data-a="close">End</button>`
    );
    try {
      const s = await navigator.mediaDevices.getUserMedia({ video: true, audio: true });
      setActiveStream(s);
      $('cam').srcObject = s;
      $('cm').textContent = 'Camera ready (preview).';
    } catch {
      $('cm').textContent = 'Camera/mic not available or permission denied.';
    }
    return 1;
  },
  async plan() {
    const errEl = $('se');
    errEl.textContent = '';
    try {
      await api.createPlan({ title: $('st').value.trim(), description: $('sd').value.trim(), price: Number($('sp').value) });
      showToast('Plan submitted for approval.', 'ok');
      await renderView();
    } catch (err) {
      errEl.textContent = err.message;
    }
    return 1;
  },
  async sub(_el, v) {
    const id = toIntId(v);
    if (id) {
      await api.subscribePlan(id);
      showToast('Subscribed!', 'ok');
    }
  },
  async cont() {
    const errEl = $('ce2');
    errEl.textContent = '';
    try {
      await api.createContent({
        type: $('ct').value,
        title: $('cti').value.trim(),
        description: $('cds').value.trim(),
        https_link: $('cu').value.trim(),
      });
      showToast('Work submitted for approval.', 'ok');
      await renderView();
    } catch (err) {
      errEl.textContent = err.message;
    }
    return 1;
  },
  rep(el, v) {
    openModal(
      `<h2>Report</h2><select id="rw"><option>Abuse or harassment</option><option>Spam or scam</option><option>Inappropriate content</option><option>Fake profile</option><option>Other</option></select><button type="button" class="b" data-a="sendR" data-t="${esc(el.dataset.t)}" data-v="${esc(v)}">Submit report</button> <button type="button" class="b s" data-a="close">Cancel</button>`
    );
    return 1;
  },
  async sendR(el, v) {
    const id = toIntId(v);
    if (!id) return 1;
    await api.createReport({ target_type: el.dataset.t, target_id: id, reason: $('rw').value });
    closeModal();
    showToast('Thanks. The admin will review your report.', 'ok');
    return 1;
  },
  async ap(_el, v) { const id = toIntId(v); if (id) await api.adminDecidePlan(id, 'approve'); },
  async rj(_el, v) { const id = toIntId(v); if (id) await api.adminDecidePlan(id, 'reject'); },
  async cok(_el, v) { const id = toIntId(v); if (id) await api.adminDecideContent(id, 'approve'); },
  async cno(_el, v) { const id = toIntId(v); if (id) await api.adminDecideContent(id, 'reject'); },
  async bulkPlans() {
    const q = await api.adminQueue();
    await Promise.all((q.plans || []).map((p) => api.adminDecidePlan(p.id, 'approve')));
    showToast('All pending plans approved.', 'ok');
  },
  async bulkContent() {
    const q = await api.adminQueue();
    await Promise.all((q.content || []).map((c) => api.adminDecideContent(c.id, 'approve')));
    showToast('All pending content approved.', 'ok');
  },
  async gok(_el, v) { const id = toIntId(v); if (id) await api.adminDecideGroupReq(id, 'approve'); },
  async gno(_el, v) { const id = toIntId(v); if (id) await api.adminDecideGroupReq(id, 'reject'); },
  async rdis(_el, v) { const id = toIntId(v); if (id) await api.adminHandleReport(id, 'dismiss'); },
  async rdel(_el, v) { const id = toIntId(v); if (id) await api.adminHandleReport(id, 'remove_content'); },
  async ban(_el, v) { const id = toIntId(v); if (id) await api.adminHandleReport(id, 'suspend'); },
  warn(_el, v) {
    const id = toIntId(v);
    if (!id) return 1;
    openModal(
      `<h2>Warn user</h2><textarea id="wr" rows="3" maxlength="200" placeholder="Reason (the user will see this)"></textarea><div class="err" id="we" role="alert"></div><button type="button" class="b" data-a="warn2" data-v="${id}">Send warning</button>`
    );
    return 1;
  },
  async warn2(_el, v) {
    const id = toIntId(v);
    if (!id) return 1;
    try {
      await api.adminWarnUser(id, $('wr').value.trim());
      closeModal();
      showToast('Warning sent.', 'ok');
      await renderView();
    } catch (err) {
      $('we').textContent = err.message;
    }
    return 1;
  },
  async warnHist(_el, v) {
    const id = toIntId(v);
    if (!id) return 1;
    const res = await api.adminUserWarnings(id);
    openModal(
      `<h2>Warning history</h2>${(res.items || []).map((w) => `<div class="msg"><div>${esc(w.reason)}</div><div class="sm mut">${esc(formatDate(w.created_at))}</div></div>`).join('') || '<p class="mut">No warnings.</p>'}<button type="button" class="b s" data-a="close">Close</button>`
    );
    return 1;
  },
  async ratHist(_el, v) {
    const id = toIntId(v);
    if (!id) return 1;
    const res = await api.adminUserRatings(id);
    openModal(
      `<h2>Rating history (Admin only)</h2>${(res.items || []).map((r) => `<div class="msg"><b>${r.stars} ★</b> by @${esc(r.rater_username)} <span class="sm mut">${esc(formatDate(r.created_at))}</span></div>`).join('') || '<p class="mut">No ratings yet.</p>'}<button type="button" class="b s" data-a="close">Close</button>`
    );
    return 1;
  },
  async sus(_el, v) { const id = toIntId(v); if (id) await api.adminBanUser(id); },
  async unban(_el, v) { const id = toIntId(v); if (id) await api.adminRestoreUser(id); },
  rm(_el, v) {
    const id = toIntId(v);
    if (id) confirmAction('Permanently remove this user and all their data?', async () => { await api.adminRemoveUser(id); await renderView(); });
    return 1;
  },
  gdel(_el, v) {
    const id = toIntId(v);
    if (id) confirmAction('Delete this group and its posts?', async () => { await api.adminDeleteGroup(id); await renderView(); });
    return 1;
  },
  yes() {
    return runConfirmCallback() || 1;
  },
  close() {
    closeModal();
    return 1;
  },
};

document.addEventListener('click', async (e) => {
  if (e.target.id === 'modal') return closeModal();
  const dd = $('notifDropdown');
  if (dd && !dd.hidden && !e.target.closest('#notifDropdown') && !e.target.closest('#notifBell')) {
    dd.hidden = true;
  }
  const el = e.target.closest('[data-a]');
  if (!el) return;
  const a = el.dataset.a;
  const v = el.dataset.v;
  if (a === 'tl' || a === 'tr') e.preventDefault();
  if (!actions[a]) return;

  el.disabled = true;
  try {
    const stay = await actions[a](el, v);
    if (stay !== 1 && store.me) await renderView();
  } catch (err) {
    showToast(err.message, 'err');
  } finally {
    if (el.isConnected) el.disabled = false;
  }
});

document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    if ($('modal').classList.contains('on')) closeModal();
    if ($('notifDropdown') && !$('notifDropdown').hidden) $('notifDropdown').hidden = true;
    closeMobileNav();
  }
  if (e.key === 'Enter' && !$('auth').hidden && e.target.tagName === 'INPUT') {
    const b = $('auth').querySelector(e.target.dataset.go || 'button.b');
    if (b) b.click();
  }
});

document.addEventListener('change', async (e) => {
  const t = e.target;
  if (t.dataset.a === 'themeSel') {
    applyTheme(t.value);
    showToast(`Theme: ${t.value}`, 'ok');
    return;
  }
  if (t.dataset.f && t.tagName === 'SELECT') {
    store.peopleFilter[t.dataset.f] = t.value;
    store.peopleFilter.offset = 0;
    await refreshPeopleGridOnly();
  }
  if (t.dataset.pc) {
    const id = toIntId(t.dataset.pc);
    if (id) {
      await api.updateCircleProgress(id, Number(t.value));
      await renderView();
    }
  }
});

document.addEventListener('input', (e) => {
  const t = e.target;
  if (t.id === 'p' && store.regStep === 3) {
    $('pm').innerHTML = passwordMeterHtml(t.value, store.regDraft.i || '', store.regDraft.n || '');
  }
  if (t.dataset.f && t.tagName === 'INPUT') {
    store.peopleFilter[t.dataset.f] = t.value;
    store.peopleFilter.offset = 0;
    clearTimeout(searchTimer);
    searchTimer = setTimeout(refreshPeopleGridOnly, 300);
  }
  if (t.dataset.admQ) {
    store.adminUserFilter.q = t.value;
    store.adminUserFilter.offset = 0;
    clearTimeout(searchTimer);
    searchTimer = setTimeout(renderView, 300);
  }
});

document.addEventListener('keyup', (e) => {
  const c = $('caps');
  if (c && e.getModifierState) c.textContent = e.getModifierState('CapsLock') ? '⚠ Caps Lock is on' : '';
});

window.addEventListener('hashchange', () => {
  if (!store.me) return;
  applyHashToStore();
  renderView();
});

let idle = Date.now();
['click', 'keydown', 'touchstart'].forEach((ev) => document.addEventListener(ev, () => { idle = Date.now(); }));
setInterval(async () => {
  if (store.me && Date.now() - idle > 6e5) {
    try {
      await api.logout();
    } catch {
      // ignore
    }
    store.me = null;
    showAuth(0);
  }
}, 3e4);

async function init() {
  try {
    await api.ensureCsrf();
    store.me = await api.getMe();
    $('auth').hidden = true;
    $('app').hidden = false;
    if (adm() && (!location.hash || location.hash === '#/home')) {
      location.hash = '#/admin';
    }
    applyHashToStore();
    startPolling();
    await renderView();
  } catch {
    showAuth(0);
  }
}

init();
