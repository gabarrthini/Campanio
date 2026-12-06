import { esc } from '../../lib/escape.js';
import { api } from '../../services/api.js';
import { store } from '../../state/store.js';
import { emptyState } from '../components/card.js';
import { progressBar } from '../components/progressBar.js';

export async function renderSettings() {
  const me = store.me;
  const [safety, blocks] = await Promise.all([api.getSafety(), api.getBlocks({ limit: 50, offset: 0 })]);
  const bl = blocks.items || [];
  const sel = (k, val) =>
    `<label class="sm" for="fv_${k}">${{ bio: 'Bio', goals: 'Goals', skills: 'Skills' }[k]}
      <select id="fv_${k}">
        <option value="all" ${val === 'all' ? 'selected' : ''}>Everyone</option>
        <option value="conn" ${val === 'conn' ? 'selected' : ''}>Connections only</option>
      </select>
    </label>`;

  return `<div class="card">
      <h2>🎨 Appearance</h2>
      <label class="sm" for="themeSel">Theme</label>
      <select id="themeSel" data-a="themeSel">
        <option value="system" ${store.theme === 'system' ? 'selected' : ''}>System default</option>
        <option value="light" ${store.theme === 'light' ? 'selected' : ''}>Light</option>
        <option value="dark" ${store.theme === 'dark' ? 'selected' : ''}>Dark</option>
      </select>
    </div>
    <div class="card">
      <h2>🔒 Privacy settings</h2>
      <label class="sm" for="wm">Who can message me</label>
      <select id="wm">
        <option value="conn" ${me.who_can_message !== 'nobody' ? 'selected' : ''}>Connections only</option>
        <option value="nobody" ${me.who_can_message === 'nobody' ? 'selected' : ''}>Nobody (pause messages)</option>
      </select>
      <label class="sm"><input type="checkbox" id="al" ${me.alias_mode ? 'checked' : ''}>Alias mode: strangers see only my first name and last initial</label>
      <label class="sm"><input type="checkbox" id="hd" ${me.hidden ? 'checked' : ''}>Hide my profile from search and recommendations</label>
      <b class="sm">Who can see each detail</b>
      ${sel('bio', me.bio_vis)}${sel('goals', me.goals_vis)}${sel('skills', me.skills_vis)}
      <button type="button" class="b" data-a="saveS">Save settings</button>
    </div>
    <div class="card">
      <h2>🛡 Safety center</h2>
      <b>Privacy strength: ${safety.score}/${safety.max}</b>
      ${progressBar(safety.score * 20)}
      ${safety.checks.map((x) => `<div class="sm">${x.ok ? '✓' : '○'} ${esc(x.label)}</div>`).join('')}
      <p class="sm mut"><b>Stay safe:</b> meet new people in public places, never share OTPs or passwords, and block and report anyone who makes you uncomfortable.</p>
    </div>
    <div class="card" style="border-color:var(--red)">
      <h2>🚨 Panic button</h2>
      <p class="mut sm">Instantly hides your profile and logs you out.</p>
      <button type="button" class="b" style="background:var(--red);color:#fff" data-a="panic">Hide me &amp; lock now</button>
    </div>
    <div class="card">
      <h2>Blocked users</h2>
      ${bl.map((b) => `<div class="msg row sp"><span>${esc(b.name)} <span class="sm mut">@${esc(b.username)}</span></span><button type="button" class="b s" data-a="unblk" data-v="${b.id}">Unblock</button></div>`).join('') || emptyState('You have not blocked anyone.')}
    </div>
    <div class="card">
      <h2>Account</h2>
      <p class="sm mut">Signed in as @${esc(me.username)}. The app locks itself after 10 minutes of inactivity.</p>
      <div class="row">
        <button type="button" class="b s" data-a="out">Lock now</button>
        <button type="button" class="b s" data-a="chpw">Change password</button>
        <button type="button" class="b d" data-a="del">Delete account</button>
      </div>
    </div>`;
}
