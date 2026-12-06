import { esc } from '../../lib/escape.js';
import { api } from '../../services/api.js';
import { store } from '../../state/store.js';
import { avatar } from '../components/avatar.js';
import { emptyState } from '../components/card.js';
import { pagerHtml } from '../components/pager.js';
import { starsHtml } from '../components/rating.js';
import { tag } from '../components/tag.js';

export async function renderPeople() {
  const F = store.peopleFilter;
  const [reqsData, pplData] = await Promise.all([
    api.getRequests({ limit: 50, offset: 0 }),
    api.getPeople({
      q: F.q,
      interest: F.interest,
      year: F.year,
      level: F.level,
      looking_for: F.looking_for,
      limit: F.limit,
      offset: F.offset,
    }),
  ]);
  const inc = reqsData.items || [];
  const L = pplData.items || [];

  return `${
    inc.length
      ? `<div class="card"><h2>Connection requests</h2>${inc
          .map(
            (c) => `<div class="row sp msg">
              <span><b>${esc(c.name)}</b> <span class="mut sm">@${esc(c.username)} · ${esc(c.dept || '')}</span></span>
              <span>
                <button type="button" class="b" data-a="acc" data-v="${c.id}">Accept</button>
                <button type="button" class="b s" data-a="dec" data-v="${c.id}">Decline</button>
              </span>
            </div>`
          )
          .join('')}</div>`
      : ''
  }
  <div class="card">
    <h2>🔍 Find your Companio</h2>
    <label class="sr-only" for="pf_q">Search people</label>
    <input id="pf_q" placeholder="Search name, department or skill…" value="${esc(F.q || '')}" data-f="q">
    <div class="row">
      <input style="flex:2;min-width:140px" aria-label="Filter by interest or goal" placeholder="Interest or goal" value="${esc(F.interest || '')}" data-f="interest">
      <select style="flex:1;min-width:120px" aria-label="Filter by year" data-f="year">
        <option value="">Any year</option>
        ${[1, 2, 3, 4].map((y) => `<option value="${y}" ${F.year == y ? 'selected' : ''}>Year ${y}</option>`).join('')}
      </select>
      <select style="flex:1;min-width:130px" aria-label="Filter by level" data-f="level">
        <option value="">Any level</option>
        ${['Beginner', 'Intermediate', 'Advanced'].map((l) => `<option ${F.level === l ? 'selected' : ''}>${l}</option>`).join('')}
      </select>
      <select style="flex:1;min-width:140px" aria-label="Filter by looking for" data-f="looking_for">
        <option value="">Looking for (any)</option>
        ${['Study partner', 'Project partner', 'Mentor', 'Exam partner', 'Hobby companion', 'Hackathon teammate'].map((x) => `<option ${F.looking_for === x ? 'selected' : ''}>${x}</option>`).join('')}
      </select>
    </div>
  </div>
  <div id="peopleResults">
    ${renderPeopleGrid(L, pplData.total || 0, F)}
  </div>`;
}

export function renderPeopleGrid(items, total, F) {
  const cards = items
    .map((u) => {
      const bt =
        u.conn_status === 'none'
          ? !u.allow_requests
            ? tag('Requests off')
            : `<button type="button" class="b" data-a="req" data-v="${u.id}">Connect</button>`
          : u.conn_status === 'ok'
            ? tag('✓ Connected', 'g')
            : u.conn_status === 'pend_sent'
              ? tag('Request sent')
              : `<button type="button" class="b" data-a="acc" data-v="${u.id}">Accept</button>`;

      return `<div class="card">
        <div class="row">
          ${avatar(u.name)}
          <div>
            <h3>${esc(u.name)}</h3>
            <div class="mut sm">@${esc(u.username)} · ${esc(u.dept || '')} · Year ${esc(u.year || '-')} · ${esc(u.level || '')}</div>
          </div>
        </div>
        <p>${tag(`⭐ ${u.match.pct}% Match`, 'g')} ${starsHtml(u.rating)}</p>
        <p class="sm">${u.match.common.length ? 'You both like: ' + esc(u.match.common.join(', ')) : 'No common interests yet'}</p>
        <div>${(u.interests || []).map((i) => tag(i)).join('')}</div>
        <div class="row sp" style="margin-top:8px">
          <span>${bt}${u.conn_status === 'ok' ? ` <button type="button" class="b s" data-a="rate" data-v="${u.id}">★ Rate</button> <button type="button" class="b d" data-a="dis" data-v="${u.id}">Remove</button>` : ''}</span>
          <span>
            <button type="button" class="b s" data-a="view" data-v="${u.id}">View</button>
            <button type="button" class="b d" data-a="blk" data-v="${u.id}">Block</button>
            <button type="button" class="b d" data-a="rep" data-t="user" data-v="${u.id}">⚑ Report</button>
          </span>
        </div>
      </div>`;
    })
    .join('');

  return `<div class="grid">${cards || emptyState('No students found.')}</div>${pagerHtml(F.offset, F.limit, total, 'peoplePage')}`;
}

export async function renderPublicProfile(username) {
  try {
    const u = await api.getPersonByUsername(username);
    if (u.restricted) {
      return `<div class="card"><h2>${esc(u.name)}</h2><p class="mut">@${esc(u.username)} — This profile is visible to connections only.</p><a class="b s" href="#/people">← Back to People</a></div>`;
    }
    return `<div class="card">
      <div class="row sp">
        <div class="row">${avatar(u.name)}<div><h2>${esc(u.name)}</h2><div class="mut sm">@${esc(u.username)} · ${esc(u.dept || '')} · Year ${esc(u.year || '-')} · ${esc(u.level || '')}</div></div></div>
        <a class="b s" href="#/people">← Back</a>
      </div>
      <p>${starsHtml(u.rating)}</p>
      <p>${u.bio_private ? '🔒 Bio is private' : esc(u.bio || '')}</p>
      <p class="sm"><b>Goals:</b> ${u.goals_private ? '🔒' : esc((u.goals || []).join(', ') || '-')}<br>
      <b>Skills:</b> ${u.skills_private ? '🔒' : esc((u.skills || []).join(', ') || '-')}<br>
      <b>Looking for:</b> ${esc((u.looking_for || []).join(', ') || '-')}</p>
      <h3>Highlights</h3>
      ${(u.highlights || []).map((h) => `<div class="msg">${tag(h.audience === 'all' ? 'Public' : 'Connections only', h.audience === 'all' ? 'g' : '')}<div>${esc(h.body)}</div></div>`).join('') || emptyState('No highlights visible to you.')}
    </div>`;
  } catch (err) {
    return `<div class="card"><div class="err">${esc(err.message)}</div><a class="b s" href="#/people">← Back to People</a></div>`;
  }
}
