import { esc } from '../../lib/escape.js';
import { openModal, setConfirmCallback } from './modal.js';

export function confirmAction(message, onConfirm) {
  setConfirmCallback(onConfirm);
  openModal(
    `<p>${esc(message)}</p>
     <div class="row">
       <button type="button" class="b" data-a="yes">Yes</button>
       <button type="button" class="b s" data-a="close">Cancel</button>
     </div>`
  );
}
