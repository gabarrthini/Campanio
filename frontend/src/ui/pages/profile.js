import { esc } from '../../lib/escape.js';
import { profileCompleteness } from '../../lib/format.js';
import { api } from '../../services/api.js';
import { store } from '../../state/store.js';
import { avatar } from '../components/avatar.js';
import { emptyState } from '../components/card.js';
import { progressBar } from '../components/progressBar.js';
import { starsHtml } from '../components/rating.js';
import { tag } from '../components/tag.js';

export async function renderProfile() {
  const me = store.me;
  const p = await api.getPerson(me.id);
  const myHls = p.highlights || [];
  const comp = profileCompleteness(me);

  return `<div class="card">
      <h2>Profile completeness: ${comp.pct}%</h2>
      ${progressBar(comp.pct)}
      ${comp.missing.length ? `<div class="sm mut">Next steps: ${comp.missing.map((m) => esc(m)).join(' · ')}</div>` : '<div class="sm" style="color:var(--grn)">✓ Profile complete!</div>'}
    </div>
    <div class="card">
      <div class="row">
        ${avatar(me.name)}
        <div>
          <h2 style="margin:0">${esc(me.name)}</h2>
          <div class="mut sm">@${esc(me.username)} · ${esc(me.dept || '')}</div>
          <div>${starsHtml(p.rating)}</div>
        </div>
      </div>
      <label class="sm" for="bio">Bio</label>
      <textarea id="bio" rows="2" maxlength="200">${esc(me.bio || '')}</textarea>
      <label class="sm" for="int">Interests &amp; hobbies (comma separated, max 20)</label>
      <input id="int" value="${esc((me.interests || []).join(', '))}">
      <label class="sm" for="gl">Goals (Placement, UPSC, GATE, Startup…)</label>
      <input id="gl" value="${esc((me.goals || []).join(', '))}">
      <label class="sm" for="sk">Skills</label>
      <input id="sk" value="${esc((me.skills || []).join(', '))}">
      <label class="sm">I am looking for</label>
      <div>${['Study partner', 'Project partner', 'Mentor', 'Exam partner', 'Hobby companion', 'Hackathon teammate']
        .map(
          (x) =>
            `<label class="sm" style="margin-right:12px;white-space:nowrap"><input type="checkbox" class="lk" value="${esc(x)}" ${(me.looking_for || []).includes(x) ? 'checked' : ''}>${esc(x)}</label>`
        )
        .join('')}</div>
      <h3 style="margin-top:14px">🔒 Privacy</h3>
      <label class="sm" for="vis">Who can view my profile</label>
      <select id="vis">
        <option value="all" ${me.profile_vis !== 'conn' ? 'selected' : ''}>Everyone in college</option>
        <option value="conn" ${me.profile_vis === 'conn' ? 'selected' : ''}>Only my connections</option>
      </select>
      <label class="sm"><input type="checkbox" id="rq" ${me.allow_requests ? 'checked' : ''}>Allow connection requests</label>
      <p class="sm mut">Your email and phone are never shown to other users.</p>
      <div class="err" id="pe" role="alert"></div>
      <button type="button" class="b" data-a="saveP">Save profile</button>
    </div>
    <div class="card">
      <h2>⭐ Post a highlight</h2>
      <label class="sr-only" for="ht">Highlight text</label>
      <textarea id="ht" rows="2" maxlength="300" placeholder="Share an achievement…"></textarea>
      <label class="sm" for="ha">Who can see this?</label>
      <select id="ha"><option value="all">Everyone in college</option><option value="conn">Only my connections</option></select>
      <div class="err" id="he" role="alert"></div>
      <button type="button" class="b" data-a="hl">Post highlight</button>
    </div>
    <div class="card">
      <h2>My highlights</h2>
      ${myHls
        .map(
          (h) => `<div class="msg row sp">
            <span>${esc(h.body)} ${tag(h.audience === 'all' ? 'Public' : 'Connections', h.audience === 'all' ? 'g' : '')}</span>
            <button type="button" class="b d" data-a="delh" data-v="${h.id}">Delete</button>
          </div>`
        )
        .join('') || emptyState('Nothing yet.')}
    </div>`;
}
