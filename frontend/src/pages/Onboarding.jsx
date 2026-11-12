import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { api } from '../api.js';
import { AppBar, Logo, useWorkspace } from './parts.jsx';

const STEPS = [
  ['brand', 'Your brand', 'Who the brief is for'],
  ['competitors', 'Competitors', 'Who you compare against'],
  ['market', 'Market', 'Where and when'],
  ['sources', 'Sources', 'What we collect'],
  ['review', 'Review', 'Start collecting'],
];

let nextId = 0;
const uid = () => `r${(nextId += 1)}`;
const blank = () => ({ _id: uid(), name: '', website: '', instagram: '', facebook_page: '', logo_url: '' });
const fromBrand = (b) => ({ _id: uid(), name: b.name || '', website: b.website || '', instagram: b.instagram || '', facebook_page: b.facebook_page || '', logo_url: b.logo_url || '' });
const clean = (b) => Object.fromEntries(Object.entries(b).filter(([k]) => k !== '_id').map(([k, v]) => [k, typeof v === 'string' ? v.trim() || null : v]));

/** Website field that reads name, logo and socials from the homepage. */
function BrandEditor({ value, onChange, autoFocus, onRemove, label }) {
  const [state, setState] = useState(value.name ? 'done' : 'idle');
  const [note, setNote] = useState('');
  const set = (k) => (e) => onChange({ ...value, [k]: e.target.value });

  async function detect() {
    if (!value.website.trim()) return;
    setState('busy'); setNote('');
    try {
      const d = await api('/detect', { method: 'POST', body: { website: value.website } });
      onChange({
        ...value, website: d.website || value.website, name: value.name || d.name || '',
        instagram: value.instagram || d.instagram || '', facebook_page: value.facebook_page || d.facebook_page || '',
        logo_url: value.logo_url || d.logo_url || '',
      });
      setNote(d.error || (d.instagram || d.facebook_page ? 'Found on your site. Check before continuing.' : 'We found the name but no social links. Add them below.'));
    } catch (x) { setNote(x.message); }
    setState('done');
  }

  return (
    <div className="be">
      <div className="be-top">
        <label className="fld grow"><span>{label}</span>
          <input value={value.website} onChange={set('website')} placeholder="brand.com" inputMode="url" autoFocus={autoFocus}
                 onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); detect(); } }} />
        </label>
        <button type="button" className="btn" onClick={detect} disabled={state === 'busy' || !value.website.trim()}>
          {state === 'busy' ? 'Reading site' : 'Find details'}
        </button>
        {onRemove && <button type="button" className="iconbtn" onClick={onRemove} aria-label={`Remove ${value.name || 'this competitor'}`}>×</button>}
      </div>
      {note && <p className="be-note" role="status">{note}</p>}
      {(state === 'done' || value.name) && (
        <div className="be-grid">
          <Logo src={value.logo_url} name={value.name} size={44} />
          <label className="fld"><span>Brand name</span><input value={value.name} onChange={set('name')} required /></label>
          <label className="fld"><span>Instagram</span><input value={value.instagram} onChange={set('instagram')} placeholder="handle" /></label>
          <label className="fld"><span>Facebook page</span><input value={value.facebook_page} onChange={set('facebook_page')} placeholder="page name or id" /></label>
        </div>
      )}
    </div>
  );
}

function CheckGrid({ items, value, onChange, name }) {
  const toggle = (x) => onChange(value.includes(x) ? value.filter((v) => v !== x) : [...value, x]);
  return (
    <fieldset className="checks"><legend className="sr">{name}</legend>
      {items.map((x) => (
        <label key={x} className="chk"><input type="checkbox" checked={value.includes(x)} onChange={() => toggle(x)} /><span>{x}</span></label>
      ))}
    </fieldset>
  );
}

export default function Onboarding() {
  const { slug, step = 'brand' } = useParams();
  const nav = useNavigate();
  const [ws, setWs, loadErr] = useWorkspace(slug);
  const [opts, setOpts] = useState(null);
  const [form, setForm] = useState(null);
  const [err, setErr] = useState('');
  const [saving, setSaving] = useState(false);
  const head = useRef(null);
  const idx = Math.max(0, STEPS.findIndex((s) => s[0] === step));

  useEffect(() => { api('/options').then(setOpts); }, []);
  useEffect(() => {
    if (!ws || form) return;
    const client = ws.brands.find((b) => b.role === 'client');
    const comps = ws.brands.filter((b) => b.role === 'competitor').map(fromBrand);
    setForm({
      client: client ? fromBrand(client) : blank(), competitors: comps.length ? comps : [blank()],
      category: ws.category, regions: ws.regions, languages: ws.languages, calendar: ws.calendar.map((r) => ({ ...r, _id: uid() })), sources: ws.sources,
    });
  }, [ws, form]);
  useEffect(() => { head.current?.focus(); setErr(''); }, [step, !!form, !!opts]); // also once the first step renders

  if (loadErr) return <div className="app"><AppBar /><main className="wrap narrow"><p className="err">{loadErr}</p></main></div>;
  if (!form || !opts) return <div className="app"><AppBar /><main className="wrap narrow"><div className="skel" style={{ height: 320 }} /></main></div>;

  const up = (k, v) => setForm({ ...form, [k]: v });
  const comps = form.competitors.filter((c) => c.name.trim());

  function check() {
    if (step === 'brand' && !form.client.name.trim()) return 'Add your brand’s website, then check its name.';
    if (step === 'competitors' && !comps.length) return 'Add at least one competitor.';
    if (step === 'sources' && !form.sources.length) return 'Choose at least one source.';
    return '';
  }

  async function save() {
    const body = {
      brand: { client: clean(form.client) },
      competitors: { competitors: comps.map(clean) },
      market: { category: form.category, regions: form.regions, languages: form.languages,
                calendar: form.calendar.filter((r) => r.date && r.name.trim()).map(({ date, name }) => ({ date, name: name.trim() })) },
      sources: { sources: form.sources },
    }[step];
    if (body) setWs(await api(`/workspaces/${slug}/setup`, { method: 'PUT', body }));
  }

  async function next(e) {
    e.preventDefault();
    const problem = check();
    if (problem) { setErr(problem); return; }
    setSaving(true);
    try {
      if (step === 'review') {
        await api(`/workspaces/${slug}/build`, { method: 'POST' });
        nav(`/w/${slug}/building`);
        return;
      }
      await save();
      nav(`/w/${slug}/setup/${STEPS[idx + 1][0]}`);
    } catch (x) { setErr(x.message); } finally { setSaving(false); }
  }

  const cat = opts.categories.find((c) => c.id === form.category);

  return (
    <div className="app">
      <AppBar><span className="crumb">{ws.name}</span></AppBar>
      <div className="ob">
        <nav className="ob-rail" aria-label="Setup steps">
          <ol>
            {STEPS.map(([id, t, d], i) => (
              <li key={id} className={i === idx ? 'on' : i < idx ? 'done' : ''}>
                {i <= idx ? <Link to={`/w/${slug}/setup/${id}`} aria-current={i === idx ? 'step' : undefined}><span className="ob-n">{i < idx ? '✓' : i + 1}</span><span><b>{t}</b><small>{d}</small></span></Link>
                  : <span className="ob-off"><span className="ob-n">{i + 1}</span><span><b>{t}</b><small>{d}</small></span></span>}
              </li>
            ))}
          </ol>
          <p className="ob-count" aria-hidden="true">Step {idx + 1} of {STEPS.length}</p>
        </nav>

        <form className="ob-main" onSubmit={next} noValidate>
          {step === 'brand' && <>
            <h1 ref={head} tabIndex={-1}>Which brand is this brief for?</h1>
            <p className="ob-lede">Paste the website. We read the name, logo and social links from its homepage.</p>
            <BrandEditor label="Website" value={form.client} onChange={(v) => up('client', v)} autoFocus />
          </>}

          {step === 'competitors' && <>
            <h1 ref={head} tabIndex={-1}>Who does {form.client.name || 'your brand'} compete with?</h1>
            <p className="ob-lede">Up to {opts.max_competitors}. Three to six gives the clearest brief.</p>
            <div className="be-list">
              {form.competitors.map((c, i) => (
                <BrandEditor key={c._id} label={`Competitor ${i + 1}`} value={c}
                  onChange={(v) => up('competitors', form.competitors.map((x, j) => (j === i ? v : x)))}
                  onRemove={form.competitors.length > 1 ? () => up('competitors', form.competitors.filter((_, j) => j !== i)) : null} />
              ))}
            </div>
            {form.competitors.length < opts.max_competitors &&
              <button type="button" className="btn add" onClick={() => up('competitors', [...form.competitors, blank()])}>Add another competitor</button>}
          </>}

          {step === 'market' && <>
            <h1 ref={head} tabIndex={-1}>Where and when do these brands compete?</h1>
            <h2 className="ob-h2">Category</h2>
            <fieldset className="radios"><legend className="sr">Category</legend>
              {opts.categories.map((c) => (
                <label key={c.id} className="radio">
                  <input type="radio" name="cat" checked={form.category === c.id}
                         onChange={() => setForm({ ...form, category: c.id, calendar: c.calendar.map((r) => ({ ...r, _id: uid() })) })} />
                  <span>{c.label}</span>
                </label>
              ))}
            </fieldset>
            <h2 className="ob-h2">States <small>Leave empty for all of India</small></h2>
            <CheckGrid name="States" items={opts.regions} value={form.regions} onChange={(v) => up('regions', v)} />
            <h2 className="ob-h2">Ad languages to split by</h2>
            <CheckGrid name="Languages" items={opts.languages} value={form.languages} onChange={(v) => up('languages', v)} />
            <h2 className="ob-h2">Calendar <small>{cat?.label} preset. Edit dates to match this client.</small></h2>
            <table className="cal">
              <thead><tr><th scope="col">Date</th><th scope="col">Occasion</th><th><span className="sr">Remove</span></th></tr></thead>
              <tbody>
                {form.calendar.map((r, i) => (
                  <tr key={r._id}>
                    <td><input type="date" aria-label={`Date for ${r.name}`} value={r.date}
                               onChange={(e) => up('calendar', form.calendar.map((x, j) => (j === i ? { ...x, date: e.target.value } : x)))} /></td>
                    <td><input aria-label="Occasion" value={r.name}
                               onChange={(e) => up('calendar', form.calendar.map((x, j) => (j === i ? { ...x, name: e.target.value } : x)))} /></td>
                    <td><button type="button" className="iconbtn" aria-label={`Remove ${r.name}`} onClick={() => up('calendar', form.calendar.filter((_, j) => j !== i))}>×</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
            <button type="button" className="btn add" onClick={() => up('calendar', [...form.calendar, { _id: uid(), date: '', name: '' }])}>Add a date</button>
          </>}

          {step === 'sources' && <>
            <h1 ref={head} tabIndex={-1}>What should we collect?</h1>
            <p className="ob-lede">Each source is public. None of them publish spend for Indian ads, so we never estimate it.</p>
            <div className="srcs">
              {Object.entries(opts.sources).map(([id, s]) => (
                <label key={id} className="src">
                  <input type="checkbox" checked={form.sources.includes(id)}
                         onChange={() => up('sources', form.sources.includes(id) ? form.sources.filter((x) => x !== id) : [...form.sources, id])} />
                  <span><b>{s.label}</b><span className="src-g">{s.gives}</span><span className="src-c">Can’t see: {s.cannot}</span></span>
                </label>
              ))}
            </div>
          </>}

          {step === 'review' && <>
            <h1 ref={head} tabIndex={-1}>Ready to collect</h1>
            <dl className="review">
              <div><dt>Brand</dt><dd className="rv-b"><Logo src={form.client.logo_url} name={form.client.name} size={28} />{form.client.name}</dd></div>
              <div><dt>Competitors</dt><dd>{comps.map((c) => <span key={c.name} className="rv-b"><Logo src={c.logo_url} name={c.name} size={28} />{c.name}</span>)}</dd></div>
              <div><dt>Market</dt><dd>{cat?.label} · {form.regions.length ? form.regions.join(', ') : 'All of India'}{form.languages.length ? ` · ${form.languages.join(', ')}` : ''}</dd></div>
              <div><dt>Calendar</dt><dd>{form.calendar.filter((r) => r.date && r.name.trim()).length} dates</dd></div>
              <div><dt>Sources</dt><dd>{form.sources.map((s) => opts.sources[s].label).join(', ')}</dd></div>
            </dl>
            <p className="ob-lede">Collection runs in the background. You can close this page and come back.</p>
          </>}

          {err && <p className="err" role="alert">{err}</p>}
          <div className="ob-foot">
            {idx > 0 ? <Link className="btn" to={`/w/${slug}/setup/${STEPS[idx - 1][0]}`}>Back</Link> : <span />}
            <button className="btn btn-ink btn-lg" disabled={saving}>{saving ? 'Saving' : step === 'review' ? 'Start collecting' : 'Continue'}</button>
          </div>
        </form>
      </div>
    </div>
  );
}
