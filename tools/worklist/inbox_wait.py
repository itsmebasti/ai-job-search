"""Waits until the worklist page has sent a new message, prints it and exits."""
import json, os, sys, time
# personal data lives in <repo>/documents (ignored by git); override with WORKLIST_DIR
HERE = os.environ.get("WORKLIST_DIR") or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "documents"))
INBOX = os.path.join(HERE, "page-inbox.jsonl"); SEEN = os.path.join(HERE, "page-inbox.seen")
def lines():
    try:
        return [l for l in open(INBOX, encoding="utf-8").read().splitlines() if l.strip()]
    except OSError:
        return []
try:
    seen = int(open(SEEN).read().strip() or 0)
except (OSError, ValueError):
    seen = len(lines())
    open(SEEN, "w").write(str(seen))
deadline = time.time() + float(sys.argv[1]) if len(sys.argv) > 1 else None
while True:
    cur = lines()
    if len(cur) > seen:
        time.sleep(1.5)  # collect messages sent in quick succession
        cur = lines()
        for l in cur[seen:]:
            sys.stdout.buffer.write((l + "\n").encode("utf-8"))
        open(SEEN, "w").write(str(len(cur)))
        break
    if deadline and time.time() > deadline:
        print("NO_MESSAGE"); break
    time.sleep(2)
