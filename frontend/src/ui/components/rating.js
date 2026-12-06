export function starsHtml(rating) {
  if (!rating || !rating.count) {
    return '<span class="sm mut">No ratings yet</span>';
  }
  const rounded = Math.round(rating.avg);
  return `<span style="color:#e0a100;white-space:nowrap" title="${rating.avg.toFixed(1)} from ${rating.count} rating(s)">${'★'.repeat(rounded)}${'☆'.repeat(5 - rounded)} <span class="sm mut">${rating.avg.toFixed(1)} (${rating.count})</span></span>`;
}

export function starBtns(selected) {
  return [1, 2, 3, 4, 5]
    .map(
      (n) =>
        `<button type="button" class="b s" style="font-size:24px;padding:2px 9px;color:${n <= selected ? '#e0a100' : 'var(--mut)'}" data-a="star" data-v="${n}" aria-label="Rate ${n} stars">${n <= selected ? '★' : '☆'}</button>`
    )
    .join('');
}
