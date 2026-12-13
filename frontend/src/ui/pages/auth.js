import { esc } from '../../lib/escape.js';
import { ACTIVITIES, SKILLS, passwordMeterHtml } from '../../lib/safety.js';
import { store } from '../../state/store.js';
import { chips } from '../components/chip.js';

export function renderAuth(step) {
  store.regStep = step || 0;
  if (!store.regStep) store.regDraft = {};
  const rg = store.regDraft;
  const dots = (n) =>
    `<div class="steps"><i class="on"></i><i class="${n > 1 ? 'on' : ''}"></i><i class="${n > 2 ? 'on' : ''}"></i></div><div class="sm mut">Step ${n} of 3</div>`;

  let body = '';
  if (!store.regStep) {
    const isAdmin = store.loginMode === 'admin';
    body = `<div class="row" style="margin:12px 0 6px;gap:8px">
        <button type="button" class="b ${isAdmin ? 's' : ''}" style="flex:1" data-a="loginMode" data-v="user">Student Login</button>
        <button type="button" class="b ${isAdmin ? '' : 's'}" style="flex:1" data-a="loginMode" data-v="admin">Admin Login</button>
      </div>
      <h1 style="font-size:22px;margin:10px 0 4px">${isAdmin ? 'Admin Portal' : 'Find people who share your goals'}</h1>
      <p class="mut" style="margin-top:0">${isAdmin ? 'Log in with administrator credentials.' : 'Log in to your private college network.'}</p>
      <label class="sm" for="i">${isAdmin ? 'Admin ID / username' : 'College ID / username'}</label>
      <input id="i" autocomplete="username" placeholder="${isAdmin ? 'e.g. Mcet@official' : 'e.g. priya'}" autocapitalize="off">
      <label class="sm" for="p">Password</label>
      <div style="position:relative">
        <input id="p" type="password" placeholder="Enter password" autocomplete="current-password" style="padding-right:56px">
        <button type="button" class="b s sm-btn" data-a="eye" aria-label="Show or hide password" style="position:absolute;right:5px;top:8px">👁</button>
      </div>
      <div class="sm" id="caps" style="color:#ffcf6b;min-height:18px"></div>
      <div class="err" id="e" role="alert"></div>
      <button type="button" class="b" style="width:100%" data-a="login">${isAdmin ? 'Log in as Admin' : 'Log in'}</button>
      ${isAdmin ? '' : '<p class="sm mut" style="text-align:center">New here? <a href="#/register" data-a="tr">Create an account</a></p>'}
      <p class="sm mut">🔒 Passwords are salted and hashed. Accounts lock for 5 minutes after 5 wrong tries, and the app auto-locks after 10 minutes idle.</p>`;
  } else if (store.regStep === 1) {
    body = `${dots(1)}<h1 style="font-size:22px;margin:10px 0 4px">Create your account</h1>
      <label class="sm" for="i">College ID / username</label>
      <input id="i" autocomplete="username" autocapitalize="off" placeholder="4-20 letters, numbers or _" value="${esc(rg.i || '')}">
      <label class="sm" for="n">Full name</label>
      <input id="n" autocomplete="name" value="${esc(rg.n || '')}">
      <label class="sm" for="d">Department</label>
      <input id="d" list="dl" placeholder="e.g. ECE" value="${esc(rg.d || '')}">
      <datalist id="dl">${['CSE', 'IT', 'ECE', 'EEE', 'MECH', 'CIVIL', 'AI & DS', 'MBA', 'Science', 'Arts'].map((x) => `<option>${x}</option>`).join('')}</datalist>
      <div class="row" style="flex-wrap:nowrap">
        <div style="flex:1"><label class="sm" for="y">Year</label><select id="y">${[1, 2, 3, 4].map((y) => `<option value="${y}" ${rg.y == y ? 'selected' : ''}>Year ${y}</option>`).join('')}</select></div>
        <div style="flex:1"><label class="sm" for="lv">Learning level</label><select id="lv">${['Beginner', 'Intermediate', 'Advanced'].map((l) => `<option ${rg.lv === l ? 'selected' : ''}>${l}</option>`).join('')}</select></div>
      </div>
      <div class="err" id="e" role="alert"></div>
      <button type="button" class="b" style="width:100%" data-a="next1">Next: skills &amp; interests →</button>
      <p class="sm mut" style="text-align:center">Have an account? <a href="#/login" data-a="tl">Log in</a></p>`;
  } else if (store.regStep === 2) {
    body = `${dots(2)}<h1 style="font-size:22px;margin:10px 0 4px">Hi ${esc((rg.n || '').split(' ')[0])}, what are you into?</h1>
      <p class="mut sm" style="margin-top:0">Pick at least 3. This is how we find your best matches.</p>
      <div style="font-weight:700;margin-top:8px">Your skills</div>
      <div>${chips('sk', SKILLS, rg.sk || [], rg.csk || [])}</div>
      <div class="row" style="flex-wrap:nowrap">
        <input id="cs" maxlength="40" aria-label="Custom skill" placeholder="Not listed? Add your skill" data-go='[data-a="addc"][data-g="sk"]'>
        <button type="button" class="b s" data-a="addc" data-g="sk">Add</button>
      </div>
      <div style="font-weight:700;margin-top:8px">Interested activities</div>
      <div>${chips('ac', ACTIVITIES, rg.ac || [], rg.cac || [])}</div>
      <div class="row" style="flex-wrap:nowrap">
        <input id="cx" maxlength="40" aria-label="Custom activity" placeholder="Not listed? Add your activity" data-go='[data-a="addc"][data-g="ac"]'>
        <button type="button" class="b s" data-a="addc" data-g="ac">Add</button>
      </div>
      <div class="err" id="e" role="alert"></div>
      <div class="row" style="flex-wrap:nowrap">
        <button type="button" class="b s" data-a="back1">← Back</button>
        <button type="button" class="b" style="flex:1" data-a="next2">Next: password →</button>
      </div>`;
  } else {
    body = `${dots(3)}<h1 style="font-size:22px;margin:10px 0 4px">Secure your account</h1>
      <label class="sm" for="p">Create a strong password</label>
      <input id="p" type="password" autocomplete="new-password" value="${esc(rg.p || '')}">
      <div id="pm">${passwordMeterHtml(rg.p || '', rg.i || '', rg.n || '')}</div>
      <label class="sm" for="p2">Confirm password</label>
      <input id="p2" type="password" autocomplete="new-password" value="${esc(rg.p2 || '')}">
      <label class="sm" style="display:flex;align-items:center;gap:6px;margin-top:6px">
        <input type="checkbox" id="rulesOk" ${rg.rulesOk ? 'checked' : ''}>I agree to follow the college community &amp; safety rules.
      </label>
      <div class="err" id="e" role="alert"></div>
      <div class="row" style="flex-wrap:nowrap">
        <button type="button" class="b s" data-a="back2">← Back</button>
        <button type="button" class="b" style="flex:1" data-a="reg">Create account</button>
      </div>`;
  }

  return `<div class="card"><div class="brand"><div class="logo" aria-hidden="true">C</div><span>Campanio</span></div>${body}</div>`;
}
