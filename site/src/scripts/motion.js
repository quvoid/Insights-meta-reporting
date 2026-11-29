// Motion for the public site, with GSAP (3.13+ is free, ScrollTrigger included).
// Rules: everything still reads with JavaScript off; nothing moves for people who prefer reduced motion;
// words are wrapped with their spaces kept, so headings keep their exact text for readers and tests.
import gsap from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';

gsap.registerPlugin(ScrollTrigger);
const REDUCE = matchMedia('(prefers-reduced-motion: reduce)').matches;
const FINE = matchMedia('(hover: hover) and (pointer: fine)').matches;
const EASE = 'power3.out';

/** Wraps each word in a span (keeping the spaces between them as text) and returns the inner spans. */
function words(el) {
  const parts = el.textContent.trim().split(/\s+/);
  el.textContent = '';
  const out = [];
  parts.forEach((w, i) => {
    const o = document.createElement('span'); o.className = 'w';
    const n = document.createElement('span'); n.className = 'wi'; n.textContent = w;
    o.appendChild(n); el.appendChild(o); out.push(n);
    if (i < parts.length - 1) el.appendChild(document.createTextNode(' '));
  });
  return out;
}

function hero() {
  const title = document.querySelector('[data-hero="title"]');
  if (!title) return;
  if (REDUCE) return;
  const ws = words(title);
  const tl = gsap.timeline({ defaults: { ease: EASE } });
  tl.from('[data-hero="eyebrow"]', { y: 10, autoAlpha: 0, duration: .5 })
    .from(ws, { yPercent: 110, duration: .9, stagger: .045 }, .05)
    .from('[data-hero="sub"]', { y: 14, autoAlpha: 0, duration: .6 }, '-=.5')
    .from('[data-hero="acts"] > *', { y: 12, autoAlpha: 0, duration: .5, stagger: .08 }, '-=.4')
    .from('[data-hero="tick"]', { y: 10, autoAlpha: 0, duration: .5 }, '-=.3')
    .from('.shot', { y: 40, autoAlpha: 0, rotateX: 10, transformPerspective: 1200, transformOrigin: '50% 0', duration: 1 }, '-=.6')
    .from('.sources > *', { y: 8, autoAlpha: 0, duration: .4, stagger: .05 }, '-=.5');
}

function shot() {
  const el = document.querySelector('.shot');
  if (!el || REDUCE) return;
  // Settles flat as it scrolls up, like a sheet laid on a desk.
  gsap.fromTo(el, { rotateX: 6, transformPerspective: 1200, transformOrigin: '50% 0' }, { rotateX: 0, ease: 'none', scrollTrigger: { trigger: el, start: 'top 85%', end: 'top 30%', scrub: .6 } });
}

function ticker() {
  const wrap = document.querySelector('.tick-w');
  if (!wrap) return;
  const lines = [...wrap.querySelectorAll('.tick-l')];
  if (lines.length < 2 || REDUCE) return;
  let i = 0;
  const show = (n) => lines.forEach((l, k) => l.setAttribute('aria-hidden', k === n ? 'false' : 'true'));
  const step = () => {
    const cur = lines[i], next = lines[(i + 1) % lines.length];
    gsap.timeline({ onComplete: () => { i = (i + 1) % lines.length; show(i); gsap.delayedCall(3.4, step); } })
      .to(cur, { yPercent: -60, autoAlpha: 0, duration: .45, ease: 'power2.in' })
      .fromTo(next, { yPercent: 60, autoAlpha: 0 }, { yPercent: 0, autoAlpha: 1, duration: .55, ease: EASE }, '-=.1');
  };
  gsap.set(lines.slice(1), { autoAlpha: 0 });
  gsap.delayedCall(3.6, step);
}

function reveals() {
  const items = gsap.utils.toArray('[data-reveal]');
  if (!items.length) return;
  if (REDUCE) { gsap.set(items, { clearProps: 'all' }); return; }
  // Items inside a group stagger together; the rest reveal on their own.
  const grouped = new Set();
  gsap.utils.toArray('[data-reveal-group]').forEach((g) => {
    const kids = [...g.querySelectorAll('[data-reveal]')];
    kids.forEach((k) => grouped.add(k));
    gsap.from(kids, { y: 22, autoAlpha: 0, duration: .7, ease: EASE, stagger: .07, scrollTrigger: { trigger: g, start: 'top 82%', once: true } });
  });
  items.filter((el) => !grouped.has(el)).forEach((el) => {
    gsap.from(el, { y: 18, autoAlpha: 0, duration: .7, ease: EASE, scrollTrigger: { trigger: el, start: 'top 86%', once: true } });
  });
}

/** Bars grow and list rows slide in when their panel scrolls into view (demo panels, feature pages). */
function demos() {
  gsap.utils.toArray('.demo-lg, .demo-sm').forEach((d) => {
    const grow = d.querySelectorAll('[data-grow]'), ins = d.querySelectorAll('[data-in]'), cells = d.querySelectorAll('[data-cell]');
    if (REDUCE) return;
    const tl = gsap.timeline({ scrollTrigger: { trigger: d, start: 'top 85%', once: true } });
    if (ins.length) tl.from(ins, { y: 10, autoAlpha: 0, duration: .45, ease: EASE, stagger: .07 }, 0);
    if (grow.length) tl.from(grow, { scaleX: 0, scaleY: (i, el) => (el.style.getPropertyValue('--h') ? 0 : 1), transformOrigin: 'left bottom', duration: .8, ease: EASE, stagger: .05 }, .1);
    if (cells.length) tl.from(cells, { opacity: 0, scaleY: .3, transformOrigin: 'bottom', duration: .5, stagger: .025 }, .1);
  });
}

function counts() {
  gsap.utils.toArray('[data-count]').forEach((el) => {
    const end = +el.dataset.count, suf = el.dataset.suffix || '';
    if (REDUCE) { el.textContent = end.toLocaleString('en-IN') + suf; return; }
    const o = { v: 0 };
    gsap.to(o, { v: end, duration: 1.3, ease: 'power2.out', scrollTrigger: { trigger: el, start: 'top 90%', once: true },
      onUpdate: () => { el.textContent = Math.round(o.v).toLocaleString('en-IN') + suf; } });
  });
}

/** Buttons lean towards the cursor a little, and snap back. Desktop pointers only. */
function magnetic() {
  if (!FINE || REDUCE) return;
  gsap.utils.toArray('.go').forEach((b) => {
    const x = gsap.quickTo(b, 'x', { duration: .35, ease: 'power3' }), y = gsap.quickTo(b, 'y', { duration: .35, ease: 'power3' });
    b.addEventListener('mousemove', (e) => { const r = b.getBoundingClientRect(); x((e.clientX - r.left - r.width / 2) * .18); y((e.clientY - r.top - r.height / 2) * .22); });
    b.addEventListener('mouseleave', () => { x(0); y(0); });
  });
}

/** The scroll story: pinned on wide screens, the stage swaps as each beat comes up. */
function story() {
  const root = document.querySelector('.story');
  if (!root) return;
  const beats = gsap.utils.toArray('.beat', root), stages = gsap.utils.toArray('.stage', root);
  const mm = gsap.matchMedia();
  mm.add('(min-width: 861px) and (prefers-reduced-motion: no-preference)', () => {
    gsap.set(stages, { autoAlpha: 0, y: 24 });
    gsap.set(stages[0], { autoAlpha: 1, y: 0 });
    gsap.set(beats.slice(1), { opacity: .35 });
    const inner = (st) => { const tl = gsap.timeline();
      const ins = st.querySelectorAll('[data-in], [data-word]'), grow = st.querySelectorAll('[data-grow]');
      if (ins.length) tl.from(ins, { y: 8, autoAlpha: 0, duration: .35, stagger: .05, ease: EASE }, 0);
      if (grow.length) tl.from(grow, { scaleX: 0, transformOrigin: 'left', duration: .6, stagger: .06, ease: EASE }, .15);
      return tl; };
    const tl = gsap.timeline({ scrollTrigger: { trigger: root.querySelector('.story-in'), start: 'top top+=72', end: `+=${beats.length * 90}%`, pin: true, scrub: .5, anticipatePin: 1 } });
    tl.add(inner(stages[0]), 0);
    beats.forEach((b, i) => {
      if (i === 0) return;
      tl.to(stages[i - 1], { autoAlpha: 0, y: -24, duration: .4, ease: 'power2.in' }, i)
        .to(beats[i - 1], { opacity: .35, duration: .3 }, i)
        .to(stages[i], { autoAlpha: 1, y: 0, duration: .4, ease: EASE }, i + .25)
        .to(beats[i], { opacity: 1, duration: .3 }, i + .2)
        .add(inner(stages[i]), i + .35);
    });
    tl.to({}, { duration: .6 });
    return () => {};
  });
  mm.add('(max-width: 860px), (prefers-reduced-motion: reduce)', () => {
    gsap.set([...stages, ...beats], { clearProps: 'all' });
    if (REDUCE) return;
    stages.forEach((st) => {
      const ins = st.querySelectorAll('[data-in], [data-word]'), grow = st.querySelectorAll('[data-grow]');
      const tl = gsap.timeline({ scrollTrigger: { trigger: st, start: 'top 85%', once: true } });
      if (ins.length) tl.from(ins, { y: 8, autoAlpha: 0, duration: .4, stagger: .05, ease: EASE }, 0);
      if (grow.length) tl.from(grow, { scaleX: 0, transformOrigin: 'left', duration: .7, stagger: .06, ease: EASE }, .1);
    });
  });
}

/** The statement paragraph brightens word by word as it scrolls through the middle of the screen. */
function statement() {
  const p = document.querySelector('[data-stmt]');
  if (!p) return;
  // Keep the bold lead as one unit; split the rest into words.
  const lead = p.querySelector('b');
  const rest = document.createElement('span');
  while (lead && lead.nextSibling) rest.appendChild(lead.nextSibling);
  p.appendChild(document.createTextNode(' '));
  p.appendChild(rest);
  const ws = words(rest);
  if (REDUCE) return;
  gsap.fromTo([lead, ...ws].filter(Boolean), { opacity: .22 }, { opacity: 1, stagger: .04, ease: 'none', scrollTrigger: { trigger: p, start: 'top 78%', end: 'bottom 45%', scrub: .4 } });
}

function nav() {
  // The header gets a hairline once the page has scrolled.
  const h = document.querySelector('.hdr');
  if (!h) return;
  const set = () => h.classList.toggle('scrolled', scrollY > 8);
  set(); addEventListener('scroll', set, { passive: true });
}

hero(); shot(); ticker(); reveals(); demos(); counts(); magnetic(); story(); statement(); nav();
