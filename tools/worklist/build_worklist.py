"""Build the application worklist page (documents/bewerbungsliste.html).

Usage:  python tools/worklist/build_worklist.py [repo_root]

Reads the scored postings from job_scraper/seen_jobs.json and merges them with the
personal files in documents/ (all optional, all ignored by git):

  worklist_config.json     salary anchors, tags, CV paths, extra rows, speculative list
  worklist_extras.json     per posting: stated salary, how to apply, location text
  worklist_drafts.json     per posting: cover text draft
  worklist_subjects.json   per posting: mail subject
  worklist_forms.json      per posting: what the application form asks for
  worklist_where.json      per posting: [channel, address] the application goes to
  worklist_freelance.json  freelance projects (second tab)
  worklist_company.json    projects a company could bid for (third tab)

See tools/worklist/README.md and tools/worklist/examples/ for the file formats.
The page text is German.
"""
import json, os, re, sys
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
repo = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.abspath(os.path.join(HERE, "..", ".."))
DOC = os.path.join(repo, "documents")
sys.path.insert(0, os.path.join(repo, "tools"))


def load(name, default):
    path = os.path.join(DOC, name)
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


state = {}
seen_path = os.path.join(repo, "job_scraper", "seen_jobs.json")
if os.path.exists(seen_path):
    with open(seen_path, encoding="utf-8") as fh:
        state = json.load(fh)
jobs = state.get("seen", state.get("jobs", state)) if isinstance(state, dict) else state
if isinstance(jobs, list):
    jobs = {j.get("key", str(i)): j for i, j in enumerate(jobs)}

cfg = load("worklist_config.json", {})
extra = load("worklist_extras.json", {})
drafts = load("worklist_drafts.json", {})
subjects = load("worklist_subjects.json", {})
forms = load("worklist_forms.json", {})
where = load("worklist_where.json", {})
overrides = cfg.get("overrides", {})

# Salary anchors are the assistant's own estimates, not figures from the employers.
# Each entry is [key fragment, text]; the first fragment found in the posting key wins.
def anchor_for(key):
    for frag, text in cfg.get("anchors", []):
        if frag in key:
            return text
    return cfg.get("default_anchor", "")


# seen_jobs.json does not keep the posting language, so German postings are listed by key fragment.
CV = {k: os.path.join(repo, v) for k, v in cfg.get("cv", {}).items()}
CV_LABEL = {"de": "deutsche Fassung", "en": "englische Fassung"}
def cv_ref(lang):
    return [CV_LABEL.get(lang, lang), CV[lang]] if lang in CV else None
def cv_for(key):
    return cv_ref("de" if any(f in key for f in cfg.get("german_postings", [])) else "en")


def tags_for(key, score):
    t = []
    if any(f in key for f in cfg.get("local", [])): t.append("Lokal")
    if (score or 0) >= 80: t.append("Passt sehr gut")
    if any(f in key for f in cfg.get("well_paid", [])): t.append("Zahlt gut")
    return t


rows = []
for key, j in jobs.items():
    if not isinstance(j, dict) or j.get("rank_score") is None:
        continue
    e = dict(extra.get(key, {})); e.update(overrides.get(key, {}))
    rows.append({
        "key": key, "score": j.get("rank_score"), "verdict": j.get("rank_verdict") or "",
        "title": j.get("title", ""), "company": j.get("company", ""),
        "url": e.get("url") or j.get("url", ""),
        "loc": e.get("loc") or j.get("location", ""), "locv": j.get("location_verdict") or "",
        "salary": e.get("salary") or "", "apply": e.get("apply") or "", "anchor": anchor_for(key),
        "tags": tags_for(key, j.get("rank_score")), "draft": drafts.get(key, ""), "subject": subjects.get(key, ""),
        "form": forms.get(key, ""), "cv": cv_for(key), "where": where.get(key) or ["Portal, über den Link der Anzeige", ""],
        "strengths": j.get("strengths") or [], "gaps": j.get("gaps") or [],
        "jobstatus": j.get("status", ""),
        "posted": j.get("posted_date") or "", "seen": j.get("first_seen") or "",
    })

# Rows that are not in seen_jobs.json: speculative applications ("ini:<name>") and
# postings the user picked without a score ("own:<slug>").
for x in cfg.get("extra_rows", []):
    k = x["key"]
    rows.append({
        "key": k, "score": x.get("score"), "scoreLabel": x.get("scoreLabel"), "verdict": "", "title": x["title"], "company": x["company"],
        "url": x.get("url", ""), "loc": x.get("loc", ""), "locv": x.get("locv", ""), "salary": x.get("salary", ""),
        "apply": x.get("apply", ""), "anchor": x.get("anchor") or anchor_for(k), "tags": x.get("tags", []),
        "draft": drafts.get(k, ""), "subject": subjects.get(k, ""), "form": forms.get(k) or x.get("form", ""),
        "where": where.get(k) or x.get("where") or ["Portal, über den Link der Anzeige", ""], "cv": cv_ref(x.get("cv", "de")),
        "strengths": x.get("strengths", []), "gaps": x.get("gaps", []), "jobstatus": "new"})

freelance = load("worklist_freelance.json", {"projects": [], "skipped": "", "stand": ""})
for f in freelance["projects"]:
    k = "fl:" + f["id"]; u = f.get("url") or (freelance.get("base_url", "") + f.get("slug", ""))
    rows.append({"key": k, "fl": True, "posted": f.get("posted") or "", "score": f.get("score"), "verdict": f.get("verdict", ""), "title": f["title"], "company": f["agency"], "url": u,
        "loc": f["frame"], "locv": f.get("locv", ""), "salary": "kein Budget genannt" if "Budget" not in f["frame"] else "Budget steht in der Anzeige", "apply": f.get("send", ""), "anchor": f["rate"],
        "tags": (["Passt sehr gut"] if (f.get("score") or 0) >= 80 else []), "draft": drafts.get(k, ""), "subject": subjects.get(k, ""), "form": f.get("send", ""),
        "where": where.get(k) or [freelance.get("apply_via") or "Portal, Knopf „Bewerben“ am Projekt", u], "cv": cv_ref("en" if f.get("lang") == "en" else "de"),
        "strengths": f.get("strengths") or [f["what"]], "gaps": f.get("gaps") or [], "jobstatus": "new"})

# Third tab: tenders and requests a company (not the candidate alone) could take on.
company = load("worklist_company.json", {"projects": []})
# min_people keeps single-person roles out: those belong in the freelance tab.
company["projects"] = [f for f in company["projects"] if not company.get("min_people") or f.get("people") is None or f["people"] >= company["min_people"]]
for f in company["projects"]:
    rows.append({"key": "co:" + f["id"], "co": True, "topics": f.get("topics") or [], "people": f.get("people"), "capacity": f.get("capacity", ""), "rate": f.get("rate"),
        "rateNote": f.get("rate_note", ""), "posted": f.get("posted") or "", "due": f.get("due") or "", "entryRank": f.get("entry_rank"), "effortHours": f.get("effort_hours"),
        "group": f.get("group", ""), "land": f.get("land", ""), "volumeEur": f.get("volume_eur"), "start": f.get("start") or "", "staff": f.get("staff", ""), "eligible": f.get("eligible", ""), "eligibleWhy": f.get("eligible_why", ""), "entry": f.get("entry", ""), "entryWhy": f.get("entry_why", ""), "effort": f.get("effort", ""),
        "score": f.get("score"), "verdict": "", "title": f["title"], "company": f["buyer"] + " · " + f["kind"], "url": f["url"],
        "loc": f["frame"], "locv": "", "salary": "", "apply": f.get("next", ""), "anchor": f.get("volume", ""), "tags": [], "draft": "", "subject": "", "form": "",
        "where": None, "cv": None, "strengths": f.get("strengths") or [], "gaps": f.get("gaps") or [], "jobstatus": "new"})
rows.sort(key=lambda r: (0 if "Lokal" in r.get("tags", []) else 1, -(r["score"] if r["score"] is not None else 100)))

# Postings at the same company that are both a weaker fit and not better paid than another one there.
# pay_top maps a key fragment to the top of the stated range (in thousands).
def pay_top(key):
    for f, v in cfg.get("pay_top", {}).items():
        if f in key: return v
    return 0
def company_slug(key):
    s = key.split("_")[0]
    return re.sub(r"-(gmbh|co|kg|se|inc|ag)\b", "", s).strip("-")
by_company = {}
for r in rows:
    by_company.setdefault(company_slug(r["key"]), []).append(r)
for group in by_company.values():
    for r in group:
        better = [o for o in group if o is not r and o.get("locv") != "FAIL" and (o["score"] or 0) > (r["score"] or 0) and r["score"] is not None and pay_top(o["key"]) >= pay_top(r["key"])]
        r["weaker"] = max(better, key=lambda o: o["score"])["title"] if better else ""

# Speculative list: [name, place, why, contact, url]
initiative = cfg.get("initiative", [])
ini_drafts = {r[0]: drafts["ini:" + r[0]] for r in initiative if ("ini:" + r[0]) in drafts}
data = json.dumps({
    "company": {k: v for k, v in company.items() if k != "projects"}, "companyCount": len(company["projects"]),
    "freelance": freelance, "rows": rows, "initiative": initiative, "iniDrafts": ini_drafts,
    "iniWhere": {r[0]: where.get("ini:" + r[0]) or ["E-Mail oder Formular laut Anlaufstelle in der Tabelle", ""] for r in initiative},
    "iniCv": cv_ref("de"),
    "iniForms": {r[0]: forms.get("ini:" + r[0], "") for r in initiative},
    "iniSubjects": {r[0]: subjects.get("ini:" + r[0], "") for r in initiative}}, ensure_ascii=False).replace("</", "<\\/")

page = """<!doctype html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Bewerbungsliste</title>
<style>
:root{--bg:#f6f5f2;--card:#ffffff;--ink:#1c1b19;--mute:#6b675f;--line:#dedad2;--acc:#1f5f8b;--good:#2e7d4f;--warn:#a9651b;--bad:#a23a3a;--chip:#ecebe6}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#17181a;--card:#202225;--ink:#ecebe7;--mute:#a09c94;--line:#34373b;--acc:#7db6de;--good:#74c494;--warn:#e0a45c;--bad:#e08080;--chip:#2a2d31}}
:root[data-theme=dark]{--bg:#17181a;--card:#202225;--ink:#ecebe7;--mute:#a09c94;--line:#34373b;--acc:#7db6de;--good:#74c494;--warn:#e0a45c;--bad:#e08080;--chip:#2a2d31}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:1000px;margin:0 auto;padding:24px 16px 80px}
h1{font-size:26px;margin:0 0 4px}h2{font-size:18px;margin:36px 0 10px}
.sub{color:var(--mute);margin:0 0 18px}
.bar{position:sticky;top:0;background:var(--bg);padding:10px 0;display:flex;gap:10px;flex-wrap:wrap;align-items:center;border-bottom:1px solid var(--line);z-index:2}
.bar input[type=search]{flex:1;min-width:180px;padding:8px 10px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--ink);font:inherit}
.bar label{color:var(--mute);font-size:14px;white-space:nowrap}
.count{margin-left:auto;color:var(--mute);font-size:14px}
.job{background:var(--card);border:1px solid var(--line);border-radius:12px;margin:10px 0;padding:14px 16px}
.job.done{opacity:.55}
.head{display:grid;grid-template-columns:52px 1fr auto;gap:12px;align-items:start}
.score{font-weight:700;font-size:20px;text-align:center;border-radius:10px;padding:6px 0;background:var(--chip)}
.s-hi{color:var(--good)}.s-mid{color:var(--warn)}.s-lo{color:var(--mute)}
.t a{color:var(--acc);font-weight:600;text-decoration:none;font-size:16px;overflow-wrap:anywhere}.t a:hover{text-decoration:underline}
.co{color:var(--mute)}
.meta{display:flex;flex-wrap:wrap;gap:6px;margin-top:6px}
.chip{background:var(--chip);border-radius:999px;padding:2px 10px;font-size:13px}
.chip.flag{color:var(--warn)}.chip.fail{color:var(--bad)}
.anchor{margin-top:8px;font-size:14px}
.star{color:#e0a100;font-size:17px}.chip.tag{background:transparent;border:1px solid #e0a100;color:var(--ink)}
.bar select{font:inherit;color:var(--ink);background:var(--card);border:1px solid var(--line);border-radius:8px;padding:7px 8px}
.dwrap{position:relative;margin-top:10px;background:var(--card);border-radius:8px}
.dback,textarea.draft{font:14px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;padding:8px 10px;border:1px solid var(--line);border-radius:8px;white-space:pre-wrap;overflow-wrap:break-word;word-break:normal;box-sizing:border-box;width:100%;height:360px;overflow-y:scroll;margin:0;letter-spacing:normal;tab-size:4}
.dback{position:absolute;inset:0;color:transparent;pointer-events:none;border-color:transparent}
.dback mark{background:#f2a33a;color:transparent;border-radius:3px}
textarea.draft{position:relative;display:block;background:transparent;resize:none;min-height:0}
.btn:disabled{opacity:.45;cursor:not-allowed}
.warnhint{color:var(--bad);font-weight:600}
.subjrow{display:flex;gap:8px;align-items:center;margin-top:10px;flex-wrap:wrap}.subjrow label{color:var(--mute);font-size:14px}.subjrow input{flex:1;min-width:220px;font:inherit;color:var(--ink);background:var(--card);border:1px solid var(--line);border-radius:8px;padding:7px 10px}
.msgrow{display:flex;gap:8px;align-items:flex-start;margin-top:10px}.msgrow textarea.msg{flex:1;margin-top:0;min-height:44px}
.chat{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:10px 14px;margin:12px 0}.chat summary{cursor:pointer;font-weight:600}
.replies{max-height:220px;overflow-y:auto;margin-top:8px}.reply{border-left:3px solid var(--acc);padding:4px 10px;margin:8px 0;white-space:pre-wrap}.rts{font-size:12px;color:var(--mute)}
#newver{margin:8px 0}
.btn.small{padding:3px 9px;font-size:13px;margin-left:6px;text-decoration:none;display:inline-block}.whereinfo code{background:var(--card);padding:2px 6px;border-radius:6px}
.forminfo{margin-top:10px;padding:8px 10px;border-radius:8px;background:var(--chip);font-size:14px}
.lockinfo{margin-top:8px;padding:8px 10px;border-radius:8px;background:var(--chip);color:var(--good);font-size:14px}
textarea[readonly],input[readonly]{opacity:.85;cursor:default}
.btnrow{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:8px}
.btn{font:inherit;padding:7px 12px;border-radius:8px;border:1px solid var(--acc);background:var(--acc);color:var(--card);cursor:pointer}
.btn.ghost{background:transparent;color:var(--acc)}
.hint{font-size:13px;color:var(--mute)}
.save{font-size:13px;color:var(--good)}.save.bad{color:var(--bad);font-weight:600}
select,textarea{font:inherit;color:var(--ink);background:var(--card);border:1px solid var(--line);border-radius:8px;padding:6px 8px}
textarea{width:100%;min-height:38px;margin-top:10px;resize:vertical}
details{margin-top:10px}summary{cursor:pointer;color:var(--mute)}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:8px}
.cols h3{font-size:13px;text-transform:uppercase;letter-spacing:.04em;color:var(--mute);margin:0 0 4px}
.cols ul{margin:0;padding-left:18px}.apply{margin-top:8px}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);vertical-align:top;font-size:14px}th{color:var(--mute);font-weight:600}
.tw{overflow-x:auto}
.tabs{display:flex;gap:6px;margin:10px 0 0;border-bottom:1px solid var(--line)}.tab{font:inherit;padding:8px 14px;border:1px solid var(--line);border-bottom:none;border-radius:10px 10px 0 0;background:transparent;color:var(--mute);cursor:pointer}.tab.on{background:var(--card);color:var(--ink);font-weight:600}
@media (max-width:640px){.head{grid-template-columns:44px 1fr}.head select{grid-column:1/-1}.cols{grid-template-columns:1fr}}
</style></head><body><main>
<h1>Bewerbungsliste</h1>
<p class="sub">Stand __STAND__ · sortiert nach Punkten aus dem Anzeigentext · Status und Notizen werden nur in diesem Browser gespeichert.</p>
<details id="chat" class="chat"><summary>Nachricht an Claude</summary><div id="replies" class="replies"></div><div id="chatrow"></div><p class="hint">Kommt in der laufenden Claude-Sitzung an, solange sie offen ist. Antworten erscheinen hier; geänderte Texte nach „Neu laden“.</p></details>
<button id="newver" class="btn" style="display:none" onclick="location.reload()">Neue Fassung der Seite verfügbar – neu laden</button>
<div class="bar">
<input type="search" id="q" placeholder="Firma oder Stelle suchen">
<select id="flt"><option value="">Alle Stellen</option><option value="star">★ Priorität</option><option value="Lokal">★ Lokal</option><option value="Passt sehr gut">★ Passt sehr gut</option><option value="Zahlt gut">★ Zahlt gut</option><option value="sent">Beworben / in Arbeit</option></select>
<label><input type="checkbox" id="hideDone" checked> Gesendete ausblenden</label>
<label><input type="checkbox" id="only60" checked> nur ab 60 Punkten</label>
<label title="Stellen, die bei derselben Firma schlechter passen und nicht besser bezahlt sind als eine andere"><input type="checkbox" id="showWeaker"> schwächere Stellen derselben Firma zeigen</label>
<span class="save" id="save"></span>
<span class="count" id="count"></span>
</div>
<div class="tabs"><button class="tab" data-tab="jobs">Stellen</button><button class="tab" data-tab="fl">Freelance-Projekte <span id="flcount"></span></button><button class="tab" data-tab="co"><span id="colabel"></span> <span id="cocount"></span></button></div>
<div id="tab-jobs">
<div id="list"></div>
<h2>Initiativbewerbungen</h2>
<div id="iniDrafts"></div>
<div class="tw"><table id="ini"><thead><tr><th>Status</th><th>Firma</th><th>Ort</th><th>Warum</th><th>Anlaufstelle</th></tr></thead><tbody></tbody></table></div>
<p class="sub" style="margin-top:24px">Stärken und Lücken stammen aus der automatischen Bewertung und sind auf Englisch. Die Gehaltsanker sind Einschätzungen aus den genannten Spannen und der Art der Rolle, keine Angaben der Firmen; die Zahl hinter „Ins Formular“ ist die, die du in ein Gehaltsfeld einträgst. Eine Spanne nennst du nur im Gespräch.</p>
</div>
<div id="tab-fl" style="display:none">
<p class="sub" id="flsub"></p>
<div id="fllist"></div>
<p class="hint" id="flskip" style="margin-top:8px"></p>
</div>
<div id="tab-co" style="display:none">
<p class="sub" id="cosub"></p>
<div class="bar" id="cobar" style="position:static;border-bottom:0;padding-top:0"><label>Sortieren <select id="cosort"></select></label> <label>Thema <select id="cotopic"></select></label> <label>Art <select id="cogroup"></select></label> <label>Land <select id="coland"></select></label> <label>Eignung <select id="coelig"></select></label> <span class="count" id="cocountshown"></span></div>
<div id="colist"></div>
<h2 id="cowaystitle">Wege ohne Ausschreibung</h2>
<div id="coways"></div>
<p class="hint" id="coskip" style="margin-top:8px"></p>
</div>
</main>
<script id="data" type="application/json">__DATA__</script>
<script>
const D = JSON.parse(document.getElementById('data').textContent);
const STATI = ['offen','beworben','Gespräch','Absage','übersprungen'];
const PROPOSAL = {}, SUBJECT = {}, TITLE = {};
D.rows.forEach(r => { PROPOSAL[r.key] = r.draft; SUBJECT[r.key] = r.subject; TITLE[r.key] = r.company + ' – ' + r.title; });
Object.keys(D.iniDrafts || {}).forEach(n => { TITLE['ini:' + n] = n + ' (Initiativ)'; PROPOSAL['ini:' + n] = D.iniDrafts[n]; SUBJECT['ini:' + n] = (D.iniSubjects || {})[n]; });
let STATE = {}, MODE = 'browser', saveTimer = null;
function setSaveInfo(text, bad){ const s = document.getElementById('save'); s.textContent = text; s.className = 'save' + (bad ? ' bad' : ''); }
async function loadState(){
  if (location.protocol.startsWith('http')) {
    try { const r = await fetch('/state', {cache: 'no-store'}); if (r.ok) { STATE = await r.json(); MODE = 'file'; setSaveInfo('Wird in Datei gespeichert'); return; } } catch(e){}
  }
  try { STATE = JSON.parse(localStorage.getItem('bw:all') || '{}') || {}; } catch(e){ STATE = {}; }
  try { for (let i = 0; i < localStorage.length; i++) { const k = localStorage.key(i); if (k && k.startsWith('bw:') && k !== 'bw:all' && !STATE[k.slice(3)]) STATE[k.slice(3)] = JSON.parse(localStorage.getItem(k)); } } catch(e){}
  setSaveInfo('Nur im Browser gespeichert – bitte über worklist_server.py öffnen', true);
}
function persist(){
  if (MODE === 'file') {
    setSaveInfo('Speichere …'); SAVING = true;
    clearTimeout(saveTimer);
    saveTimer = setTimeout(async () => {
      try { const r = await fetch('/state', {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Worklist': '1'}, body: JSON.stringify(STATE)});
        setSaveInfo(r.ok ? 'In Datei gespeichert ' + new Date().toLocaleTimeString('de-DE') : 'Speichern fehlgeschlagen', !r.ok); SAVING = false; }
      catch(e){ setSaveInfo('Speichern fehlgeschlagen – läuft worklist_server.py noch?', true); SAVING = false; }
    }, 400);
  } else { try { localStorage.setItem('bw:all', JSON.stringify(STATE)); } catch(e){} }
}
const store = {
  get(k){ return STATE[k] || {}; },
  set(k,v){ v.updated = new Date().toISOString().slice(0,10); STATE[k] = v; persist(); }
};
const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };
function statusSelect(key, onchange){
  const s = el('select'); STATI.forEach(x => { const o = el('option', null, x); o.value = x; s.appendChild(o); });
  s.value = store.get(key).status || 'offen';
  s.addEventListener('change', () => { const v = store.get(key); v.status = s.value; if (s.value === 'beworben' && !v.locked) { const t = (v.draft != null ? v.draft : (PROPOSAL[key] || '')); if (t.trim() && !hasHint(t)) { v.locked = true; v.lockedAt = today(); v.draft = t; if (v.subject == null) v.subject = SUBJECT[key] || ''; } } store.set(key, v); onchange && onchange(); });
  return s;
}
function hasHint(t){ return (t || '').indexOf('[') >= 0; }
function today(){ return new Date().toISOString().slice(0,10); }
async function copyText(btn, text, label){
  let ok = false;
  try { await navigator.clipboard.writeText(text); ok = true; } catch(e) { const ta = document.createElement('textarea'); ta.value = text; document.body.appendChild(ta); ta.select(); try { ok = document.execCommand('copy'); } catch(e2){} ta.remove(); }
  btn.textContent = ok ? 'Kopiert' : 'Kopieren fehlgeschlagen';
  setTimeout(() => { btn.textContent = label; }, 2000);
}
async function sendMsg(key, title, input, btn){
  const text = input.value.trim(); if (!text) return;
  if (MODE !== 'file') { btn.textContent = 'Nur über die Startdatei möglich'; return; }
  try { const r = await fetch('/message', {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Worklist': '1'}, body: JSON.stringify({key: key, title: title, text: text})});
    if (r.ok) { input.value = ''; btn.textContent = 'Gesendet'; } else { btn.textContent = 'Fehler'; } }
  catch(e){ btn.textContent = 'Fehler'; }
  setTimeout(() => { btn.textContent = 'An Claude senden'; }, 2500);
}
function msgRow(key, title, placeholder){
  const row = el('div', 'msgrow'); const inp = el('textarea', 'msg'); inp.placeholder = placeholder; inp.rows = 2; inp.spellcheck = true; inp.lang = 'de';
  const b = el('button', 'btn', 'An Claude senden');
  b.addEventListener('click', () => sendMsg(key, title, inp, b));
  inp.addEventListener('keydown', ev => { if (ev.key === 'Enter' && (ev.ctrlKey || ev.metaKey)) sendMsg(key, title, inp, b); });
  row.appendChild(inp); row.appendChild(b); return row;
}
let PAGEVER = null, SHOWN = 0, LASTKEY = 0, SAVING = false;
document.addEventListener('keydown', () => { LASTKEY = Date.now(); });
async function pollOutbox(){
  if (MODE !== 'file') return;
  try { const r = await fetch('/outbox', {cache: 'no-store'}); if (!r.ok) return; const o = await r.json();
    if (PAGEVER === null) PAGEVER = o.version;
    if (o.version !== PAGEVER) {
      const typing = (Date.now() - LASTKEY) < 4000;
      const unsent = [...document.querySelectorAll('textarea.msg')].some(t => t.value.trim());
      if (!typing && !unsent && !SAVING) {
        try { sessionStorage.setItem('bw:view', JSON.stringify({y: window.scrollY, open: Object.keys(OPEN).filter(k => OPEN[k]), chat: document.getElementById('chat').open})); } catch(e){}
        location.reload(); return;
      }
      document.getElementById('newver').style.display = 'inline-block';
    }
    const box = document.getElementById('replies'); const msgs = o.messages || [];
    if (msgs.length !== SHOWN) { SHOWN = msgs.length; box.textContent = ''; msgs.slice(-6).forEach(m => { const d = el('div', 'reply'); d.appendChild(el('span', 'rts', m.ts + (m.title ? ' · ' + m.title : ''))); d.appendChild(el('div', null, m.text)); box.appendChild(d); }); box.scrollTop = box.scrollHeight; document.getElementById('chat').open = true; }
  } catch(e){}
}
function draftBox(key, draft, subject, form, where, fallbackUrl, cv){
  const st = store.get(key); const locked = !!st.locked;
  const box = el('details', 'draftbox');
  box.appendChild(el('summary', null, (!draft && !locked) ? 'Bewerbung: wohin und was verlangt wird' : locked ? 'Anschreiben (gesendet am ' + (st.lockedAt || '?') + ', gesperrt)' : (draft ? 'Anschreiben-Entwurf' : 'Anschreiben (eigener Text)')));
  if (locked) box.appendChild(el('div', 'lockinfo', 'Das ist der Text, wie du ihn verschickt hast. Er ist gesperrt und wird nicht mehr überschrieben.'));
  if (where) {
    const wi = el('div', 'forminfo whereinfo'); wi.appendChild(el('strong', null, 'Wohin: ')); wi.appendChild(document.createTextNode(where[0] + ' '));
    const target = where[1] || fallbackUrl || '';
    if (target.indexOf('@') > 0 && target.indexOf('http') !== 0) {
      wi.appendChild(el('code', null, target)); const b = el('button', 'btn ghost small', 'Adresse kopieren'); b.addEventListener('click', () => copyText(b, target, 'Adresse kopieren')); wi.appendChild(b);
    } else if (target.indexOf('http') === 0) { const a = el('a', 'btn small', 'Bewerbungsseite öffnen'); a.href = target; a.target = '_blank'; a.rel = 'noopener'; wi.appendChild(a); }
    box.appendChild(wi);
  }
  if (cv) {
    const ci = el('div', 'forminfo whereinfo'); ci.appendChild(el('strong', null, 'CV: ')); ci.appendChild(document.createTextNode(cv[0] + ' '));
    const sep = String.fromCharCode(92); ci.appendChild(el('code', null, cv[1].slice(cv[1].lastIndexOf(sep) + 1)));
    const b = el('button', 'btn ghost small', 'Dateipfad kopieren'); b.addEventListener('click', () => copyText(b, cv[1], 'Dateipfad kopieren')); ci.appendChild(b);
    box.appendChild(ci);
  }
  if (form) { const fi = el('div', 'forminfo'); fi.appendChild(el('strong', null, 'Was verlangt wird: ')); fi.appendChild(document.createTextNode(form)); box.appendChild(fi); }
  const srow = el('div', 'subjrow'); srow.appendChild(el('label', null, 'Betreff'));
  const sj = el('input'); sj.type = 'text'; sj.spellcheck = true; sj.lang = (cv && cv[0].indexOf('englisch') === 0) ? 'en' : 'de'; sj.value = (st.subject != null ? st.subject : (subject || '')); sj.readOnly = locked;
  const scp = el('button', 'btn ghost', 'Betreff kopieren');
  scp.addEventListener('click', () => copyText(scp, sj.value.trim(), 'Betreff kopieren'));
  sj.addEventListener('input', () => { const v = store.get(key); v.subject = sj.value; store.set(key, v); });
  srow.appendChild(sj); srow.appendChild(scp); box.appendChild(srow);
  const wrap = el('div', 'dwrap'); const back = el('div', 'dback'); const dt = el('textarea', 'draft');
  dt.value = (st.draft != null ? st.draft : (draft || '')); dt.spellcheck = true; dt.lang = (cv && cv[0].indexOf('englisch') === 0) ? 'en' : 'de'; dt.readOnly = locked;
  if (!draft && !locked) dt.placeholder = 'Hier kannst du deinen eigenen Text einfügen und nach dem Abschicken sperren.';
  wrap.appendChild(back); wrap.appendChild(dt); box.appendChild(wrap);
  const row = el('div', 'btnrow');
  const cp = el('button', 'btn', 'Text kopieren');
  const lk = el('button', 'btn ghost', locked ? 'Entsperren' : 'Als gesendet sperren');
  const warn = el('span', 'hint warnhint', '');
  function paint(){
    const text = dt.value; back.textContent = ''; let i = 0, open = false;
    while (i < text.length) {
      const a = text.indexOf('[', i);
      if (a < 0) { back.appendChild(document.createTextNode(text.slice(i))); break; }
      let z = text.indexOf(']', a); if (z < 0) z = text.length - 1;
      back.appendChild(document.createTextNode(text.slice(i, a)));
      back.appendChild(el('mark', null, text.slice(a, z + 1))); open = true; i = z + 1;
    }
    back.appendChild(document.createTextNode(String.fromCharCode(10)));
    back.scrollTop = dt.scrollTop;
    const empty = !text.trim();
    cp.disabled = open || empty; if (!locked) lk.disabled = open || empty;
    warn.textContent = open ? 'Kopieren und Sperren sind blockiert: erst die markierten Hinweise in [ ] erledigen und aus dem Text löschen.' : '';
  }
  dt.addEventListener('input', () => { const v = store.get(key); v.draft = dt.value; store.set(key, v); paint(); });
  dt.addEventListener('scroll', () => { back.scrollTop = dt.scrollTop; });
  cp.addEventListener('click', () => { if (!cp.disabled) copyText(cp, dt.value.trim(), 'Text kopieren'); });
  lk.addEventListener('click', () => {
    const v = store.get(key);
    if (v.locked) { v.locked = false; }
    else { if (lk.disabled) return; v.locked = true; v.lockedAt = today(); v.draft = dt.value; v.subject = sj.value; if (!v.status || v.status === 'offen') v.status = 'beworben'; }
    store.set(key, v); refreshAll();
  });
  row.appendChild(cp); row.appendChild(lk);
  if (draft && !locked) {
    const rs = el('button', 'btn ghost', 'Auf Vorschlag zurücksetzen');
    rs.addEventListener('click', () => { dt.value = draft; sj.value = subject || ''; const v = store.get(key); delete v.draft; delete v.subject; store.set(key, v); paint(); });
    row.appendChild(rs);
  }
  row.appendChild(warn); box.appendChild(row);
  if (!locked) box.appendChild(msgRow(key, TITLE[key] || key, 'Feedback zu diesem Text an Claude (Strg+Enter sendet)'));
  box.addEventListener('toggle', paint);
  if (OPEN[key]) box.open = true;
  box.addEventListener('toggle', () => { OPEN[key] = box.open; });
  paint();
  return box;
}
const OPEN = {};
function renderIni(){
  const idr = document.getElementById('iniDrafts'); idr.textContent = '';
  Object.keys(D.iniDrafts || {}).forEach(name => { const card = el('div', 'job'); card.appendChild(el('strong', null, name + ' (Initiativbewerbung)')); card.appendChild(draftBox('ini:' + name, D.iniDrafts[name], (D.iniSubjects || {})[name], (D.iniForms || {})[name], (D.iniWhere || {})[name], '', D.iniCv)); idr.appendChild(card); });
}
// Company tab: sort and filter the cards that render() has put into #colist.
// "first" weighs the fit score with eligibility and the time left; the weights are a judgement call.
const CO_ELIG_W = {yes: 1, open: 0.8, unknown: 0.6, partner: 0.4, no: 0};
function coFirst(r){
  const e = CO_ELIG_W[r.eligible] ?? 0.6;
  const days = r.due ? (Date.parse(r.due) - Date.now()) / 864e5 : 60;
  const time = days < 0 ? 0 : days < 5 ? 0.5 : days < 10 ? 0.8 : 1;
  return (r.score || 0) * e * time;
}
const CO_SORTS = [
  ['due', 'Frist (nächste zuerst)', r => r.due ? Date.parse(r.due) : 1e15],
  ['first', 'Womit anfangen (Punkte × Eignung × Restzeit)', r => -coFirst(r)],
  ['score', 'Punkte (beste zuerst)', r => -(r.score == null ? -1 : r.score)],
  ['eligible', 'Eignung (erfüllbare zuerst)', r => ({yes: 0, open: 1, partner: 2, unknown: 3, no: 4})[r.eligible] ?? 3],
  ['volume', 'Volumen (größtes zuerst)', r => r.volumeEur == null ? 1e15 : -r.volumeEur],
  ['people', 'Kapazität (meiste Leute zuerst)', r => r.people == null ? 1e9 : -r.people],
  ['start', 'Geld ab wann (frühester Start zuerst)', r => r.start ? Date.parse(r.start) : 1e15],
  ['entry', 'Reinkommen (leichteste zuerst)', r => r.entryRank == null ? 1e9 : r.entryRank],
  ['effort', 'Aufwand (kleinster zuerst)', r => r.effortHours == null ? 1e9 : r.effortHours],
];
const CO_GROUPS = {tender: 'Öffentliche Ausschreibung', direct: 'Direkt vom Kunden', agency: 'Über Vermittler'};
function coPref(k, v){ try { if (v === undefined) return sessionStorage.getItem('bw:co:' + k) || ''; sessionStorage.setItem('bw:co:' + k, v); } catch(e){} return v || ''; }
function initCompanyBar(){
  const rows = D.rows.filter(r => r.co); const labels = (D.company || {}).topic_labels || {};
  const fill = (id, opts, pref) => { const s = document.getElementById(id); s.textContent = ''; opts.forEach(([v, t]) => { const o = el('option', null, t); o.value = v; s.appendChild(o); }); const p = coPref(pref) || ({elig: '!no'})[pref] || ''; if (opts.some(o => o[0] === p)) s.value = p; s.addEventListener('change', () => { coPref(pref, s.value); applyCompanyView(); }); };
  const uniq = f => [...new Set(rows.flatMap(f).filter(Boolean))];
  fill('cosort', CO_SORTS.map(x => [x[0], x[1]]), 'sort');
  fill('cotopic', [['', 'Alle']].concat(uniq(r => r.topics || []).map(t => [t, labels[t] || t])), 'topic');
  fill('cogroup', [['', 'Alle']].concat(uniq(r => [r.group]).map(g => [g, CO_GROUPS[g] || g])), 'group');
  fill('coland', [['', 'Alle']].concat(uniq(r => [r.land]).sort().map(l => [l, l])), 'land');
  const el2 = (D.company || {}).eligible_labels || {};
  fill('coelig', [['', 'Alle'], ['!no', 'ohne „nicht erfüllbar“']].concat(uniq(r => [r.eligible]).map(x => [x, el2[x] || x])), 'elig');
}
function applyCompanyView(){
  const list = document.getElementById('colist'); const sel = id => (document.getElementById(id) || {}).value || '';
  if (!document.getElementById('cosort').options.length) return;
  const byKey = {}; D.rows.forEach(r => { if (r.co) byKey[r.key] = r; });
  const sort = CO_SORTS.find(x => x[0] === sel('cosort')) || CO_SORTS[0];
  const topic = sel('cotopic'), group = sel('cogroup'), land = sel('coland'), elig = sel('coelig');
  const cards = [...list.children].filter(c => byKey[c.dataset.key]);
  cards.sort((a, b) => { const x = byKey[a.dataset.key], y = byKey[b.dataset.key]; return (sort[2](x) - sort[2](y)) || ((y.score || 0) - (x.score || 0)); });
  let n = 0;
  cards.forEach(c => { const r = byKey[c.dataset.key]; const ok = (!topic || (r.topics || []).indexOf(topic) >= 0) && (!group || r.group === group) && (!land || r.land === land) && (!elig || (elig === '!no' ? r.eligible !== 'no' : r.eligible === elig)); c.style.display = ok ? '' : 'none'; if (ok) n++; list.appendChild(c); });
  document.getElementById('cocountshown').textContent = n + ' von ' + Object.keys(byKey).length + ' angezeigt';
}
function refreshAll(){ render(); renderIni(); }
function render(){
  const q = document.getElementById('q').value.trim().toLowerCase();
  const flt = document.getElementById('flt').value; const hideDone = document.getElementById('hideDone').checked && flt !== 'sent', only60 = document.getElementById('only60').checked && flt === '';
  const jl = document.getElementById('list'), fll = document.getElementById('fllist'), col = document.getElementById('colist'); jl.textContent = ''; fll.textContent = ''; col.textContent = '';
  const CUR = ['jobs','fl','co'].find(x => document.getElementById('tab-' + x).style.display !== 'none') || 'jobs';
  let shown = 0, applied = 0, hiddenWeaker = 0;
  D.rows.forEach(r => {
    const st = store.get(r.key); const status = st.status || 'offen';
    const rt = r.co ? 'co' : r.fl ? 'fl' : 'jobs'; const mine = (rt === CUR); const list = r.co ? col : r.fl ? fll : jl;
    if (mine && (status === 'beworben' || status === 'Gespräch')) applied++;
    if (only60 && r.score != null && r.score < 60) return;
    if (hideDone && status !== 'offen') return;
    if (flt === 'sent' && status === 'offen') return;
    if (r.weaker && status === 'offen' && !document.getElementById('showWeaker').checked) { if (mine) hiddenWeaker++; return; }
    if (flt === 'star' && !(r.tags || []).length) return;
    if (flt && flt !== 'star' && flt !== 'sent' && (r.tags || []).indexOf(flt) < 0) return;
    if (q && !(r.title + ' ' + r.company).toLowerCase().includes(q)) return;
    if (mine) shown++;
    const card = el('div', 'job' + (status !== 'offen' ? ' done' : '')); card.dataset.key = r.key;
    const head = el('div', 'head');
    head.appendChild(el('div', 'score ' + ((r.score == null || r.score >= 75) ? 's-hi' : r.score >= 60 ? 's-mid' : 's-lo'), r.scoreLabel || String(r.score)));
    const t = el('div', 't');
    if ((r.tags || []).length) t.appendChild(el('span', 'star', '★ '));
    const a = el('a', null, r.title); if (/^https?:/.test(r.url)) { a.href = r.url; a.target = '_blank'; a.rel = 'noopener'; }
    t.appendChild(a); t.appendChild(el('div', 'co', r.company));
    const meta = el('div', 'meta');
    (r.tags || []).forEach(x => meta.appendChild(el('span', 'chip tag', x)));
    if (r.weaker) meta.appendChild(el('span', 'chip flag', 'schwächer als: ' + r.weaker));
    if (r.fl || r.co) {} else if (r.salary) meta.appendChild(el('span', 'chip', r.salary)); else meta.appendChild(el('span', 'chip', 'Gehalt nicht genannt'));
    if (r.loc) meta.appendChild(el('span', 'chip', r.loc));
    if (r.co && r.eligible) meta.appendChild(el('span', 'chip ' + (r.eligible === 'yes' ? 'tag' : r.eligible === 'no' ? 'fail' : 'flag'), ((D.company || {}).eligible_labels || {})[r.eligible] || r.eligible));
    if (r.co) { (r.topics || []).forEach(x => meta.appendChild(el('span', 'chip tag', ((D.company || {}).topic_labels || {})[x] || x))); if (r.capacity) meta.appendChild(el('span', 'chip', 'Kapazität: ' + r.capacity)); if (r.rate) meta.appendChild(el('span', 'chip', 'geschätzt ' + r.rate + ' €/h')); }
    const dmy = x => x.slice(8, 10) + '.' + x.slice(5, 7) + '.' + x.slice(0, 4);
    if (/^[0-9]{4}-[0-9]{2}-[0-9]{2}/.test(r.posted || '')) meta.appendChild(el('span', 'chip', 'eingestellt ' + dmy(r.posted)));
    else if (/^[0-9]{4}-[0-9]{2}-[0-9]{2}/.test(r.seen || '')) meta.appendChild(el('span', 'chip', 'gefunden ' + dmy(r.seen) + ', Einstelldatum unbekannt'));
    if (r.locv === 'FLAG') meta.appendChild(el('span', 'chip flag', 'Ort oder Reisen prüfen'));
    if (r.locv === 'FAIL') meta.appendChild(el('span', 'chip fail', 'Ort oder Reisen passt nicht'));
    if (r.jobstatus === 'expired') meta.appendChild(el('span', 'chip fail', 'geschlossen'));
    t.appendChild(meta);
    const an = el('div', 'anchor'); an.appendChild(el('strong', null, r.co ? 'Volumen: ' : r.fl ? 'Stundensatz: ' : 'Gehaltsanker: ')); an.appendChild(document.createTextNode(r.anchor)); t.appendChild(an);
    if (r.co && r.eligibleWhy) { const e0 = el('div', 'anchor'); e0.appendChild(el('strong', null, 'Eignung: ')); e0.appendChild(document.createTextNode(r.eligibleWhy)); t.appendChild(e0); }
    if (r.co && (r.start || r.staff)) { const e3 = el('div', 'anchor'); e3.appendChild(el('strong', null, 'Start und Besetzung: ')); e3.appendChild(document.createTextNode((r.start ? 'frühestens ' + r.start.slice(5, 7) + '/' + r.start.slice(0, 4) + ' (geschätzt)' : 'Start offen') + (r.staff ? ' · ' + r.staff : ''))); t.appendChild(e3); }
    if (r.co && r.entry) { const e1 = el('div', 'anchor'); e1.appendChild(el('strong', null, 'Reinkommen: ')); e1.appendChild(document.createTextNode(r.entry + '. ' + r.entryWhy)); t.appendChild(e1); const e2 = el('div', 'anchor'); e2.appendChild(el('strong', null, 'Aufwand: ')); e2.appendChild(document.createTextNode(r.effort)); t.appendChild(e2); }
    head.appendChild(t);
    head.appendChild(statusSelect(r.key, render));
    card.appendChild(head);
    const det = el('details'); det.appendChild(el('summary', null, r.co ? 'Was passt, was im Weg steht, nächster Schritt' : 'Details und Bewerbungsweg'));
    if (r.apply) { const p = el('div', 'apply'); p.appendChild(el('strong', null, r.co ? 'Nächster Schritt: ' : 'Bewerben: ')); p.appendChild(document.createTextNode(r.apply)); det.appendChild(p); }
    const cols = el('div', 'cols');
    [[r.co ? 'Was passt' : 'Stärken', r.strengths], [r.co ? 'Hürden' : 'Lücken', r.gaps]].forEach(([h, arr]) => { const c = el('div'); c.appendChild(el('h3', null, h)); const ul = el('ul'); arr.forEach(x => ul.appendChild(el('li', null, x))); c.appendChild(ul); cols.appendChild(c); });
    det.appendChild(cols); card.appendChild(det);
    if (!r.co) card.appendChild(draftBox(r.key, r.draft, r.subject, r.form, r.where, r.url, r.cv));
    if (r.co) { const ow = el('input'); ow.type = 'text'; ow.placeholder = 'Entscheidung und wer es übernimmt (z. B. machen wir, Name, bis wann)'; ow.style.cssText = 'width:100%;margin:6px 0;padding:6px 8px;border:1px solid var(--line);border-radius:6px;background:var(--card);color:var(--ink);font:inherit'; ow.value = st.owner || ''; ow.addEventListener('input', () => { const v = store.get(r.key); v.owner = ow.value; store.set(r.key, v); }); card.appendChild(ow); }
    const ta = el('textarea'); ta.spellcheck = true; ta.lang = 'de'; ta.placeholder = 'Notiz (Datum, Ansprechpartner, nächster Schritt)'; ta.value = st.note || '';
    ta.addEventListener('input', () => { const v = store.get(r.key); v.note = ta.value; store.set(r.key, v); });
    card.appendChild(ta);
    list.appendChild(card);
  });
  applyCompanyView();
  document.getElementById('count').textContent = shown + ' angezeigt · ' + applied + ' beworben' + (hiddenWeaker ? ' · ' + hiddenWeaker + ' schwächere ausgeblendet' : '');
}
(async function(){
  await loadState();
  let VIEW = null; try { VIEW = JSON.parse(sessionStorage.getItem('bw:view') || 'null'); sessionStorage.removeItem('bw:view'); } catch(e){}
  if (VIEW) (VIEW.open || []).forEach(k => { OPEN[k] = true; });
  const tb = document.querySelector('#ini tbody');
  D.initiative.forEach(r => {
    const tr = el('tr'); const td0 = el('td'); td0.appendChild(statusSelect('ini:' + r[0])); tr.appendChild(td0);
    const td1 = el('td'); const a = el('a', null, r[0]); a.href = r[4]; a.target = '_blank'; a.rel = 'noopener'; a.style.color = 'var(--acc)'; td1.appendChild(a); tr.appendChild(td1);
    tr.appendChild(el('td', null, r[1])); tr.appendChild(el('td', null, r[2])); tr.appendChild(el('td', null, r[3])); tb.appendChild(tr);
  });
  const F = D.freelance || {projects: []};
  document.getElementById('flsub').textContent = 'Stand ' + (F.stand || '') + ' · gleiche Karten wie bei den Stellen · Stundensätze sind meine Einschätzung; bei Agenturen gehört der Satz in die Bewerbung.';
  document.getElementById('flskip').textContent = (F.note ? F.note + ' ' : '') + (F.skipped || '');
  document.getElementById('flcount').textContent = '(' + F.projects.length + ')';
  const S = D.company || {};
  document.getElementById('colabel').textContent = S.label || 'Firmen-Projekte';
  if (!(D.companyCount || 0)) document.querySelector('.tab[data-tab=co]').style.display = 'none';
  document.getElementById('cosub').textContent = 'Stand ' + (S.stand || '') + ' · Aufträge, die ' + (S.name || 'die Firma') + ' als Firma annehmen könnte: öffentliche Ausschreibungen und Gesuche von Firmen. ' + (S.note || '') + ' „Womit anfangen“ gewichtet die Punkte mit Eignung und Restzeit.';
  document.getElementById('coskip').textContent = S.skipped || '';
  document.getElementById('cocount').textContent = '(' + (D.companyCount || 0) + ')';
  initCompanyBar();
  const wt = document.getElementById('cowaystitle'); if (S.ways_title) wt.textContent = S.ways_title; if (!(S.ways || []).length) wt.style.display = 'none';
  const sw = document.getElementById('coways'); (S.ways || []).forEach(w => { const c = el('div', 'job'); c.appendChild(el('strong', null, w[0])); c.appendChild(el('div', 'co', w[1])); sw.appendChild(c); });
  const showTab = t => { ['jobs','fl','co'].forEach(x => { document.getElementById('tab-' + x).style.display = x === t ? '' : 'none'; }); document.querySelectorAll('.tab').forEach(b => b.classList.toggle('on', b.dataset.tab === t)); try { sessionStorage.setItem('bw:tab', t); } catch(e){} render(); };
  document.querySelectorAll('.tab').forEach(b => b.addEventListener('click', () => showTab(b.dataset.tab)));
  let t0 = 'jobs'; try { t0 = sessionStorage.getItem('bw:tab') || 'jobs'; } catch(e){} if (location.hash === '#freelance') t0 = 'fl'; if (location.hash === '#company') t0 = 'co'; showTab(t0);
  renderIni();
  document.getElementById('chatrow').appendChild(msgRow('', 'Allgemein', 'Allgemeine Nachricht an Claude (Strg+Enter sendet)'));
  if (VIEW) { if (VIEW.chat) document.getElementById('chat').open = true; window.scrollTo(0, VIEW.y || 0); }
  pollOutbox(); setInterval(pollOutbox, 3000);
  ['q','hideDone','only60','flt','showWeaker'].forEach(id => document.getElementById(id).addEventListener('input', render));
  render();
})();
</script></body></html>"""

out = os.path.join(DOC, "bewerbungsliste.html")
open(out, "w", encoding="utf-8").write(page.replace("__DATA__", data).replace("__STAND__", cfg.get("stand") or date.today().strftime("%d.%m.%Y")))
print(len(rows), "rows ->", out)
