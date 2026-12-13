import { esc } from '../../lib/escape.js';
import { api } from '../../services/api.js';
import { store } from '../../state/store.js';
import { emptyState } from '../components/card.js';
import { tag } from '../components/tag.js';

export function highlightCard(h) {
  const me = store.me;
  const repBtn =
    h.author_id !== me.id
      ? `<button type="button" class="b d" data-a="rep" data-t="highlight" data-v="${h.id}">⚑ Report</button>`
      : '';
  return `<div class="msg">
    <div class="row sp">
      <span><b>${esc(h.author_name)}</b> ${tag(h.audience === 'all' ? 'Public' : 'Connections only', h.audience === 'all' ? 'g' : '')}</span>
      ${repBtn}
    </div>
    <div>${esc(h.body)}</div>
  </div>`;
}

export async function renderHome() {
  const me = store.me;
  const f = await api.getFeed();
  const recs = (f.recommended || []).filter((x) => !store.dismissedRecs.has(x.id));

  return `<div class="hero">
      <div class="row sp">
        <div>
          <h1>Welcome, ${esc(me.name.split(' ')[0])} 👋</h1>
          <div class="mut">Campanio connects students, faculty, and campus groups by shared goals and interests.</div>
        </div>
        ${tag(me.role === 'admin' || me.role?.startsWith('admin_') ? 'Admin' : `${me.dept || 'Student'}${me.year ? ` · Year ${me.year}` : ''}`, 'g')}
      </div>
      <div class="row" style="margin-top:14px">
        <a href="#/people" class="b sm-btn">Find People</a>
        <a href="#/groups" class="b s sm-btn">Explore Groups</a>
        <a href="#/circles" class="b s sm-btn">Goal Circles</a>
        <a href="#/subs" class="b s sm-btn">Share Work</a>
      </div>
    </div>
    ${me.warning_count ? `<div class="card" style="border-color:var(--red)">⚠ You have ${me.warning_count} warning(s) from the admin. At 3 warnings your account is suspended. Please follow the community rules.</div>` : ''}
    <div class="grid" style="margin-bottom:16px">
      <div class="card stat-card"><h3>${f.stats.connections}</h3><div class="mut sm">Connections</div></div>
      <div class="card stat-card"><h3>${f.stats.groups}</h3><div class="mut sm">Groups joined</div></div>
      <div class="card stat-card"><h3>${f.stats.pending_requests}</h3><div class="mut sm">Pending requests</div></div>
    </div>
    ${
      f.rate_suggestions && f.rate_suggestions.length
        ? `<div class="card" style="margin-top:14px">
            <h2>★ Rate your connections</h2>
            <p class="mut sm">Was anyone helpful lately? You can rate each connection once every 2 weeks.</p>
            ${f.rate_suggestions.map((u) => `<div class="row sp msg"><b>${esc(u.name)}</b><button type="button" class="b s" data-a="rate" data-v="${u.id}">★ Rate</button></div>`).join('')}
          </div>`
        : ''
    }
    <div class="card" style="margin-top:14px">
      <h2>⭐ Recommended for you</h2>
      ${
        recs
          .map(
            (x) => `<div class="row sp msg">
              <span>
                <b>${esc(x.name)}</b> ${tag(`${x.match.pct}% match`, 'g')}
                <div class="sm mut">${x.match.common.length ? 'You both like: ' + esc(x.match.common.join(', ')) : 'Complete your profile for better matches'}</div>
              </span>
              <div class="row">
                <button type="button" class="b s" data-a="view" data-v="${x.id}">View</button>
                <button type="button" class="b d" data-a="dismissRec" data-v="${x.id}" aria-label="Dismiss suggestion">✕</button>
              </div>
            </div>`
          )
          .join('') || emptyState('No recommendations yet.')
      }
    </div>
    <div class="card">
      <h2>📢 College announcements</h2>
      ${(f.announcements || []).map((p) => `<div class="msg"><b>${esc(p.author_name)}</b><div>${esc(p.body)}</div></div>`).join('') || emptyState('No announcements yet.')}
    </div>
    <div class="card">
      <h2>✨ Student highlights</h2>
      ${(f.highlights || []).map(highlightCard).join('') || emptyState('No highlights yet. Post yours from My Profile.')}
    </div>`;
}
