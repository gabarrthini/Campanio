let stream = null;
let lastFocus = null;
let confirmCallback = null;

export function setActiveStream(s) {
  stream = s;
}

export function stopCam() {
  if (stream) {
    stream.getTracks().forEach((t) => t.stop());
    stream = null;
  }
}

export function openModal(html) {
  lastFocus = document.activeElement;
  const m = document.getElementById('modal');
  const mb = document.getElementById('mb');
  mb.innerHTML = html;
  m.classList.add('on');
  m.setAttribute('aria-hidden', 'false');
  const firstFocusable = mb.querySelector('button, input, textarea, select, [tabindex]');
  if (firstFocusable) firstFocusable.focus();
}

export function closeModal() {
  const m = document.getElementById('modal');
  m.classList.remove('on');
  m.setAttribute('aria-hidden', 'true');
  stopCam();
  if (lastFocus && typeof lastFocus.focus === 'function') {
    lastFocus.focus();
    lastFocus = null;
  }
}

export function setConfirmCallback(fn) {
  confirmCallback = fn;
}

export function runConfirmCallback() {
  const fn = confirmCallback;
  confirmCallback = null;
  closeModal();
  if (fn) return fn();
}
