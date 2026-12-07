"""Search EU tender notices (TED) for full-text terms. No API key needed.

Usage:
  python tools/tenders/ted_search.py --terms "Softwareentwicklung" "software development" \
      --countries DEU FRA --since 20300101 [--json out.json]

Prints one line per notice: number | type | country | buyer | title | tender deadline |
request-to-participate deadline | estimated value. Notices below the EU thresholds are
not in TED; national portals have to be searched separately.

Open a notice at https://ted.europa.eu/en/notice/-/detail/<number>.
"""
import argparse
import json
import sys
import urllib.request

API = "https://api.ted.europa.eu/v3/notices/search"
FIELDS = ["publication-number", "notice-title", "buyer-name", "buyer-city", "buyer-country", "notice-type",
          "deadline-receipt-tender-date-lot", "deadline-receipt-request-date-lot", "estimated-value-lot",
          "procedure-type", "publication-date", "document-url-lot", "description-lot", "title-lot"]


def first(value, langs=("deu", "eng")):
    """TED returns most fields as {language: [values]} or as lists."""
    if isinstance(value, dict):
        for lang in langs:
            if lang in value:
                value = value[lang]
                break
        else:
            value = next(iter(value.values()), "")
    if isinstance(value, list):
        value = value[0] if value else ""
    return "" if value is None else str(value)


def search(query, limit=100):
    notices, page = [], 1
    while True:
        body = json.dumps({"query": query, "fields": FIELDS, "limit": limit, "page": page}).encode()
        req = urllib.request.Request(API, data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.load(resp)
        notices += data.get("notices", [])
        if len(notices) >= data.get("totalNoticeCount", 0) or not data.get("notices"):
            return notices
        page += 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--terms", nargs="+", required=True, help="full-text terms, combined with OR")
    ap.add_argument("--countries", nargs="+", default=["DEU"], help="ISO 3166-1 alpha-3 buyer countries")
    ap.add_argument("--since", required=True, help="earliest publication date, YYYYMMDD")
    ap.add_argument("--json", help="also write the raw notices to this file")
    args = ap.parse_args()

    terms = " OR ".join('FT ~ "%s"' % t.replace('"', "") for t in args.terms)
    country = ("buyer-country = %s" % args.countries[0]) if len(args.countries) == 1 else "buyer-country IN (%s)" % " ".join(args.countries)
    query = "(%s) AND %s AND publication-date >= %s" % (terms, country, args.since)
    notices = search(query)
    out = sys.stdout.buffer
    for n in notices:
        line = " | ".join([
            first(n.get("publication-number")), first(n.get("notice-type")), first(n.get("buyer-country")),
            first(n.get("buyer-name"))[:50], first(n.get("notice-title"))[:160],
            first(n.get("deadline-receipt-tender-date-lot"))[:10], first(n.get("deadline-receipt-request-date-lot"))[:10],
            first(n.get("estimated-value-lot"))])
        out.write((line + "\n").encode("utf-8"))
    out.write(("%d notices\n" % len(notices)).encode("utf-8"))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(notices, fh, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
