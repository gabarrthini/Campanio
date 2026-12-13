import { esc, safeHttpsUrl } from '../../lib/escape.js';
import { formatDate } from '../../lib/format.js';
import { can, roleLabel } from '../../lib/rbac.js';
import { api } from '../../services/api.js';
import { store } from '../../state/store.js';
import { emptyState } from '../components/card.js';
import { pagerHtml } from '../components/pager.js';
import { starsHtml } from '../components/rating.js';
import { tag } from '../components/tag.js';

const lnk = (u) => {
  const safe = safeHttpsUrl(u);
  return safe ? `<a href="${esc(safe)}" target="_blank" rel="noopener noreferrer">Open ↗</a>` : '';
};

export async function renderAdmin() {
  const me = store.me;
  const isOwner = can(me, 'owner_only');
  const canPlans = can(me, 'decide_plans');
  const canContent = can(me, 'decide_content');
  const canGroupReqs = can(me, 'decide_group_requests');
  const canReports = can(me, 'handle_reports');

  const uf = store.adminUserFilter;
  const [s, q, usersData, groupsData, auditData] = await Promise.all([
    api.adminSummary(),
    api.adminQueue(),
    isOwner ? api.adminUsers({ q: uf.q, limit: uf.limit, offset: uf.offset }) : Promise.resolve({ items: [], total: 0, admins: [] }),
    api.getGroups({ limit: 50, offset: 0 }),
    isOwner ? api.adminAuditLog({ limit: 20, offset: store.auditOffset }) : Promise.resolve({ items: [], total: 0 }),
  ]);

  store.adminPending = s.total_pending || 0;
  const P = q.plans || [];
  const C = q.content || [];
  const GR = q.group_requests || [];
  const R = q.reports || [];
  const us = usersData.items || [];
  const admins = usersData.admins || [];
  const grps = groupsData.items || [];
  const logs = auditData.items || [];

  const stBox = (n, l, h) =>
    `<div class="card" style="margin:0;${h ? 'border-color:var(--p)' : ''}"><h3 style="font-size:26px">${n}</h3><div class="mut sm">${l}</div></div>`;

  return `<div class="grid" style="margin-bottom:14px">
      ${stBox(s.students, 'Students')}
      ${stBox(s.plans_total, 'Subscription requests received', 1)}
      ${stBox(s.plans_pend, 'Plans awaiting approval', s.plans_pend)}
      ${stBox(s.content_pend, 'Content awaiting approval', s.content_pend)}
      ${stBox(s.greq_pend, 'Group requests', s.greq_pend)}
      ${stBox(s.reports_open, 'Open reports', s.reports_open)}
    </div>
    ${
      canPlans
        ? `<div class="card">
      <div class="row sp">
        <h2>💳 Subscription requests</h2>
        ${P.length > 1 ? `<button type="button" class="b s sm-btn" data-a="bulkPlans">Approve all (${P.length})</button>` : ''}
      </div>
      <div class="sm mut" style="margin-bottom:8px">Total ${s.plans_total} · Pending ${s.plans_pend} · Approved ${s.plans_ok} · Rejected ${s.plans_no}</div>
      ${P.map((p) => `<div class="msg"><b>${esc(p.title)}</b> · ₹${p.price} by ${esc(p.author_name)}<div class="sm mut">${esc(p.description)}</div><button type="button" class="b" data-a="ap" data-v="${p.id}">Approve</button> <button type="button" class="b s" data-a="rj" data-v="${p.id}">Reject</button></div>`).join('') || emptyState('Nothing pending.')}
    </div>`
        : ''
    }
    ${
      canContent
        ? `<div class="card">
      <div class="row sp">
        <h2>📄 Content approvals (${C.length})</h2>
        ${C.length > 1 ? `<button type="button" class="b s sm-btn" data-a="bulkContent">Approve all (${C.length})</button>` : ''}
      </div>
      ${C.map((c) => `<div class="msg">${tag(c.type)} <b>${esc(c.title)}</b> by ${esc(c.author_name)}<div class="sm mut">${esc(c.description)}</div>${lnk(c.https_link)}<br><button type="button" class="b" data-a="cok" data-v="${c.id}">Approve</button> <button type="button" class="b s" data-a="cno" data-v="${c.id}">Reject</button></div>`).join('') || emptyState('Nothing pending.')}
    </div>`
        : ''
    }
    ${
      canGroupReqs
        ? `<div class="card">
      <h2>👥 Group requests (${GR.length})</h2>
      ${GR.map((r) => `<div class="msg"><b>${esc(r.name)}</b> by ${esc(r.requester_name)}<div class="sm mut">${esc(r.description)} — ${esc(r.why)}</div><button type="button" class="b" data-a="gok" data-v="${r.id}">Approve</button> <button type="button" class="b s" data-a="gno" data-v="${r.id}">Reject</button></div>`).join('') || emptyState('None.')}
    </div>`
        : ''
    }
    ${
      canReports
        ? `<div class="card">
      <h2>⚑ Reports (${R.length})</h2>
      ${R.map((r) => `<div class="msg">${tag(r.target_type, 'r')} <b>${esc(r.reason)}</b> · by ${esc(r.reporter_name)}<div class="sm">${esc(r.text_snapshot || '(no snapshot)')}</div><button type="button" class="b s" data-a="rdis" data-v="${r.id}">Dismiss</button> ${r.target_type !== 'user' ? `<button type="button" class="b s" data-a="rdel" data-v="${r.id}">Remove content</button>` : ''} ${r.target_user_id && !r.target_is_admin ? `<button type="button" class="b s" data-a="warn" data-v="${r.target_user_id}">Warn</button> <button type="button" class="b" data-a="ban" data-v="${r.id}">Suspend user</button>` : ''}</div>`).join('') || emptyState('No open reports.')}
    </div>`
        : ''
    }
    ${
      isOwner
        ? `<div class="card">
      <h2>🛡 Admins (${admins.length})</h2>
      <p class="sm mut">Read-only list. Changing an admin tier is done on the server via <code>manage.py set-admin-role</code>.</p>
      <div class="tbl-wrap">
        <table class="tbl">
          <thead><tr><th>Username</th><th>Name</th><th>Tier</th></tr></thead>
          <tbody>
            ${admins.map((a) => `<tr><td>@${esc(a.username)}</td><td>${esc(a.name)}</td><td>${tag(roleLabel(a.role), 'g')}</td></tr>`).join('') || '<tr><td colspan="3" class="mut">No admins found.</td></tr>'}
          </tbody>
        </table>
      </div>
    </div>
    <div class="card">
      <h2>🧑‍🎓 Manage users</h2>
      <label class="sr-only" for="admUserQ">Search users</label>
      <input id="admUserQ" placeholder="Search users by name, @username or dept…" value="${esc(uf.q || '')}" data-adm-q="1">
      <div class="tbl-wrap">
        <table class="tbl">
          <thead><tr><th>User</th><th>Dept</th><th>Rating</th><th>Status</th><th>Actions</th></tr></thead>
          <tbody>
            ${
              us
                .map(
                  (u) => `<tr>
                    <td><b>${esc(u.name)}</b><div class="sm mut">@${esc(u.username)}</div></td>
                    <td>${esc(u.dept || '-')}</td>
                    <td>${starsHtml(u.rating)}</td>
                    <td>${u.warning_count ? tag(`⚠ ${u.warning_count}/3`, 'r') : ''}${u.banned ? tag('Suspended', 'r') : tag('Active', 'g')}</td>
                    <td>
                      <div class="row">
                        <button type="button" class="b s sm-btn" data-a="warn" data-v="${u.id}">Warn</button>
                        <button type="button" class="b s sm-btn" data-a="warnHist" data-v="${u.id}">History</button>
                        <button type="button" class="b s sm-btn" data-a="ratHist" data-v="${u.id}">Ratings</button>
                        ${u.banned ? `<button type="button" class="b s sm-btn" data-a="unban" data-v="${u.id}">Restore</button>` : `<button type="button" class="b s sm-btn" data-a="sus" data-v="${u.id}">Suspend</button>`}
                        <button type="button" class="b d" data-a="rm" data-v="${u.id}">Remove</button>
                      </div>
                    </td>
                  </tr>`
                )
                .join('') || '<tr><td colspan="5" class="mut">No students found.</td></tr>'
            }
          </tbody>
        </table>
      </div>
      ${pagerHtml(uf.offset, uf.limit, usersData.total || 0, 'admUserPage')}
    </div>`
        : ''
    }
    <div class="card">
      <h2>Manage groups</h2>
      ${grps.map((g) => `<div class="msg row sp"><span>${esc(g.name)} <span class="sm mut">${g.member_count} members</span></span>${g.official ? tag('Official', 'g') : isOwner ? `<button type="button" class="b d" data-a="gdel" data-v="${g.id}">Delete</button>` : ''}</div>`).join('')}
    </div>
    ${
      isOwner
        ? `<div class="card">
      <h2>📜 Audit log</h2>
      <div class="tbl-wrap">
        <table class="tbl">
          <thead><tr><th>Time</th><th>Actor</th><th>Action</th><th>Target</th><th>Meta</th></tr></thead>
          <tbody>
            ${logs.map((l) => `<tr><td class="sm">${esc(formatDate(l.at))}</td><td>${l.actor_id ?? '-'}</td><td>${esc(l.action)}</td><td>${esc(l.target)}</td><td class="sm mut">${esc(l.meta)}</td></tr>`).join('') || '<tr><td colspan="5" class="mut">No events.</td></tr>'}
          </tbody>
        </table>
      </div>
      ${pagerHtml(store.auditOffset, 20, auditData.total || 0, 'auditPage')}
    </div>`
        : ''
    }`;
}
