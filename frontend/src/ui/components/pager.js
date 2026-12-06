export function pagerHtml(offset, limit, total, action) {
  if (!total || total <= limit) return '';
  const hasPrev = offset > 0;
  const hasNext = offset + limit < total;
  const page = Math.floor(offset / limit) + 1;
  const pages = Math.max(1, Math.ceil(total / limit));
  return `<div class="row sp" style="margin-top:12px">
    <span class="sm mut">Page ${page} of ${pages} (${total} total)</span>
    <div class="row">
      <button type="button" class="b s sm-btn" data-a="${action}" data-v="${Math.max(0, offset - limit)}" ${hasPrev ? '' : 'disabled'}>← Prev</button>
      <button type="button" class="b s sm-btn" data-a="${action}" data-v="${offset + limit}" ${hasNext ? '' : 'disabled'}>Next →</button>
    </div>
  </div>`;
}
