export const SKILLS = [
  'Python',
  'Java',
  'C / C++',
  'Web Development',
  'Data Structures',
  'AI / ML',
  'Electronics',
  'Public Speaking',
  'UI Design',
  'Video Editing',
  'Excel',
  'Communication',
];

export const ACTIVITIES = [
  'Coding',
  'Hackathons',
  'Robotics',
  'Drawing',
  'Music',
  'Dance',
  'Cricket',
  'Football',
  'Photography',
  'Reading',
  'Gaming',
  'Fitness',
  'Volunteering',
  'Debate',
  'Space',
  'Startups',
  'UPSC prep',
  'Quiz',
];

const BAD_WORDS = [
  'fuck',
  'shit',
  'bitch',
  'bastard',
  'asshole',
  'slut',
  'idiot',
  'stupid',
  'loser',
  'kill yourself',
  'nude',
  'sex',
  'porn',
  'hate you',
];

export function unsafeHint(text) {
  if (!text) return '';
  const cleaned = text.toLowerCase().replace(/[^a-z ]/g, '');
  if (BAD_WORDS.some((w) => cleaned.includes(w))) return 'Message contains abusive language.';
  if (/https?:|www\.|(?<!@)\b[a-z0-9-]+\.com\b|\d{10}/i.test(text)) {
    return 'Links and 10-digit phone numbers are not allowed.';
  }
  return '';
}

export function passwordChecks(p, username = '', name = '') {
  const first = (name.split(' ')[0] || '').toLowerCase();
  const lower = (p || '').toLowerCase();
  return [
    ['8+ characters', p.length >= 8],
    ['Uppercase letter', /[A-Z]/.test(p)],
    ['Lowercase letter', /[a-z]/.test(p)],
    ['A number', /\d/.test(p)],
    ['A symbol (! @ # $ …)', /[^\w\s]/.test(p)],
    [
      'Not your ID, name or a common password',
      p.length > 0 &&
        !(username && lower.includes(username.toLowerCase())) &&
        !(first.length > 2 && lower.includes(first)) &&
        !/password|qwerty|12345|admin|campanio/.test(lower),
    ],
  ];
}

export function passwordMeterHtml(p, username = '', name = '') {
  const c = passwordChecks(p, username, name);
  const k = c.filter((x) => x[1]).length;
  const col = k < 4 ? '#ff6b7a' : k < 6 ? '#ffcf6b' : '#4fd1a5';
  const label = p ? (k < 4 ? 'Weak' : k < 6 ? 'Almost there' : 'Strong') : 'Enter a password';
  return `<div class="pbar"><b style="width:${(k / 6) * 100}%;background:${col}"></b></div>
<div class="sm" style="color:${col};font-weight:700">${label}</div>
${c
  .map(
    (x) =>
      `<div class="sm" style="color:${x[1] ? '#4fd1a5' : '#8a8fa6'}">${x[1] ? '✓' : '○'} ${x[0]}</div>`
  )
  .join('')}`;
}
