# Worklist page

A local page for working through applications: every scored posting as a card with
fit score, salary anchor, how to apply, a cover text draft, a status and a note.
The page text is German.

Three tabs:

- **Stellen**: scored postings from `job_scraper/seen_jobs.json`, plus rows you add by hand.
- **Freelance-Projekte**: freelance projects from `documents/worklist_freelance.json`.
- **Company tab** (label is configurable): tenders and requests a company could bid for,
  from `documents/worklist_company.json`. Hidden while that file has no projects.

## Three search contexts

The page is the shared surface for three searches. Each has a command and reads its part of
`documents/search_contexts.md` (template: `examples/search_contexts.example.md`):

| Context | Command | What it looks for |
|---|---|---|
| Employment | `/scrape`, `/rank` | postings for the candidate |
| Freelance | `/freelance` | projects the candidate takes on as a freelancer |
| Company projects | `/tenders` | public tenders and requests a company could bid for |

`/worklist setup` talks the three contexts through once and writes the file; `/worklist`
builds and serves the page. After that each search can be repeated at any time.

## Files

| File | Tracked | What it is |
|---|---|---|
| `tools/worklist/build_worklist.py` | yes | builds `documents/bewerbungsliste.html` |
| `tools/worklist/worklist_server.py` | yes | serves the page on `127.0.0.1:8765`, stores status and notes |
| `tools/worklist/inbox_wait.py` | yes | waits for a message typed on the page and prints it |
| `tools/worklist/examples/*.json` | yes | made-up examples of every data file |
| `documents/worklist_*.json` | no | your data |
| `documents/bewerbungsstatus.json` | no | status, notes and edited drafts, written by the server |
| `documents/page-inbox.jsonl`, `page-outbox.json` | no | messages between the page and a Claude Code session |

Everything under `documents/` is personal and ignored by git. Nothing in `tools/worklist/`
contains personal data: names, employers, salary figures and paths all come from the data files.

## Use

```
# copy the examples you need, then edit them
cp tools/worklist/examples/worklist_config.example.json documents/worklist_config.json

python tools/worklist/build_worklist.py      # writes documents/bewerbungsliste.html
python tools/worklist/worklist_server.py     # opens http://127.0.0.1:8765/
```

All data files are optional. Without any of them the page lists the scored postings only.

`WORKLIST_DIR` points the server and the inbox waiter at another data folder.

## Talking to a Claude Code session

The page has a message field per card and a general one. The server appends each message
to `page-inbox.jsonl`. A session runs `python tools/worklist/inbox_wait.py` in the background;
it exits as soon as a message arrives and prints it. The session answers by appending
`{"ts", "title", "text"}` to `page-outbox.json`, rebuilds the page if needed and starts the
waiter again.

The server accepts requests from this computer only and checks the `Host` and `Origin` headers.

## Data formats

See `examples/`. The keys of the per-posting files are the keys of `seen_jobs.json`
(`tools/job_key.py`). Other key prefixes:

- `ini:<name>` speculative application, listed in `worklist_config.json` under `extra_rows` or `initiative`
- `own:<slug>` posting added by hand without a score
- `fl:<id>` freelance project
- `co:<id>` company project

Fragments in `anchors`, `german_postings`, `local`, `well_paid` and `pay_top` are matched as
substrings of the posting key; in `anchors` the first match wins.
