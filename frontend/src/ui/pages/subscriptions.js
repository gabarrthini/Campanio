import { esc, safeHttpsUrl } from '../../lib/escape.js';
import { icons, illustrations } from '../../lib/icons.js';
import { api } from '../../services/api.js';
import { store } from '../../state/store.js';
import { emptyState } from '../components/card.js';
import { tag } from '../components/tag.js';

const lnk = (u) => {
  const safe = safeHttpsUrl(u);
  return safe ? `<a href="${esc(safe)}" target="_blank" rel="noopener noreferrer">Open ↗</a>` : '';
};

const statusBadge = (s) =>
  tag(s === 'ok' ? 'Approved' : s === 'no' ? 'Rejected' : 'Pending review', s === 'ok' ? 'g' : s === 'no' ? 'r' : '');

export async function renderSubscriptions() {
  const me = store.me;
  const [plansData, contData] = await Promise.all([
    api.getPlans({ limit: 50, offset: 0 }),
    api.getContent({ limit: 50, offset: 0 }),
  ]);
  const ap = plansData.explore || [];
  const myPlans = plansData.mine || [];
  const items = contData.items || [];
  const myCont = contData.mine || [];

  return `<div class="card">
      <div class="sub-head">
        <div>
          <h2>Offer a subscription</h2>
          <p class="mut sm" style="margin:0">Plans and content are reviewed by the admin before going live.</p>
        </div>
        ${illustrations.gift}
      </div>
      <label class="sm" for="st">Plan title</label>
      <input id="st" placeholder="Plan title (e.g. Weekly Python tutoring)" maxlength="80">
      <label class="sm" for="sd">Subscription benefits</label>
      <textarea id="sd" rows="2" maxlength="300" placeholder="What will subscribers get?"></textarea>
      <label class="sm" for="sp">Monthly price (INR)</label>
      <input id="sp" type="number" min="0" max="5000" placeholder="Price ₹ / month">
      <div class="err" id="se" role="alert"></div>
      <button type="button" class="b full" data-a="plan">Submit for approval</button>
    </div>
    ${myPlans.length ? `<div class="card"><h2>My plans</h2>${myPlans.map((p) => `<div class="msg row sp"><span><b>${esc(p.title)}</b> · ₹${p.price}</span>${statusBadge(p.status)}</div>`).join('')}</div>` : ''}
    <div class="card">
      <div class="sub-head">
        <div>
          <h2>Share your work</h2>
          <p class="mut sm" style="margin:0">Post a paper, presentation or video. The admin approves it before it goes live.</p>
        </div>
        ${illustrations.work}
      </div>
      <label class="sm" for="ct">Content type</label>
      <select id="ct"><option>Paper</option><option>Presentation</option><option>Video</option></select>
      <label class="sm" for="cti">Title</label>
      <input id="cti" maxlength="80" placeholder="Title">
      <label class="sm" for="cds">Short description</label>
      <textarea id="cds" rows="2" maxlength="300" placeholder="Short description"></textarea>
      <label class="sm" for="cu">HTTPS link</label>
      <input id="cu" placeholder="Link to your file or video (https://…)">
      <div class="err" id="ce2" role="alert"></div>
      <button type="button" class="b full" data-a="cont">${icons.share}<span>Share your work</span></button>
    </div>
    ${myCont.length ? `<div class="card"><h2>My posted work</h2>${myCont.map((c) => `<div class="msg row sp"><span>${tag(c.type)} ${esc(c.title)}</span>${statusBadge(c.status)}</div>`).join('')}</div>` : ''}
    <div class="card">
      <h2>Explore plans</h2>
      ${
        ap
          .map(
            (p) => `<div class="msg row sp">
              <span><b>${esc(p.title)}</b> by ${esc(p.author_name)} · ₹${p.price}<div class="sm mut">${esc(p.description)}</div></span>
              <span>${p.subscribed ? tag('Subscribed', 'g') : `<button type="button" class="b" data-a="sub" data-v="${p.id}">Subscribe</button>`} <button type="button" class="b d" data-a="rep" data-t="plan" data-v="${p.id}">⚑ Report</button></span>
            </div>`
          )
          .join('') || emptyState('No approved plans yet.')
      }
    </div>
    <div class="card">
      <h2>📚 Papers, presentations &amp; videos</h2>
      ${
        items
          .map(
            (c) => `<div class="msg">
              <div class="row sp">
                <span>${tag(c.type)} <b>${esc(c.title)}</b> by ${esc(c.author_name)}</span>
                ${c.author_id !== me.id ? `<button type="button" class="b d" data-a="rep" data-t="content" data-v="${c.id}">⚑ Report</button>` : ''}
              </div>
              <div class="sm">${esc(c.description)}</div>
              ${lnk(c.https_link)}
            </div>`
          )
          .join('') || emptyState('Nothing published yet.')
      }
    </div>`;
}
