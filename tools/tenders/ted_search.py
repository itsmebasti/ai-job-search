"""Search EU tender notices (TED). No API key needed.

Usage:
  python tools/tenders/ted_search.py --terms "Softwareentwicklung" "software development" \
      --countries DEU FRA --since 20300101 [--json out.json]
  python tools/tenders/ted_search.py --cpv 72262000 72263000 --countries DEU \
      --since 20300101 --open-only --after 2030-01-15 --criteria

--terms searches the full text, --cpv searches by subject code and so finds notices whatever
words they use; both together are combined with OR. --open-only keeps calls for competition
and prior information whose deadline has not passed. --criteria adds the mandatory selection
criteria of each notice (minimum turnover, headcount, references), read from its eForms XML.

Prints one line per notice: number | type | country | buyer | title | tender deadline |
request-to-participate deadline | estimated value. Notices below the EU thresholds are
not in TED; national portals have to be searched separately.

Open a notice at https://ted.europa.eu/en/notice/-/detail/<number>.
"""
import argparse
import html
import json
import re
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


def criteria(number, lang="DEU"):
    """Mandatory selection criteria of one notice, read from its eForms XML.

    Returns a list of texts; empty when the notice only points to the tender documents.
    """
    req = urllib.request.Request("https://ted.europa.eu/en/notice/%s/xml" % number, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            xml = resp.read().decode("utf-8", "replace")
    except OSError:
        return []
    out, seen = [], set()
    for block in re.findall(r"<efac:SelectionCriteria>(.*?)</efac:SelectionCriteria>", xml, re.S):
        texts = (re.findall(r'<cbc:Description languageID="%s">(.*?)</cbc:Description>' % lang, block, re.S)
                 or re.findall(r"<cbc:Description[^>]*>(.*?)</cbc:Description>", block, re.S))
        text = html.unescape(re.sub(r"\s+", " ", " ".join(texts))).strip()
        if text and text[:80] not in seen:
            seen.add(text[:80])
            out.append(text)
    return out


def deadline(notice):
    return (first(notice.get("deadline-receipt-tender-date-lot")) or first(notice.get("deadline-receipt-request-date-lot")))[:10]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--terms", nargs="+", default=[], help="full-text terms, combined with OR")
    ap.add_argument("--cpv", nargs="+", default=[], help="CPV subject codes, 8 digits")
    ap.add_argument("--countries", nargs="+", default=["DEU"], help="ISO 3166-1 alpha-3 buyer countries")
    ap.add_argument("--since", required=True, help="earliest publication date, YYYYMMDD")
    ap.add_argument("--open-only", action="store_true", help="only calls for competition and prior information")
    ap.add_argument("--after", help="with --open-only: drop notices whose deadline is before this date, YYYY-MM-DD")
    ap.add_argument("--criteria", action="store_true", help="also print each notice's mandatory selection criteria")
    ap.add_argument("--json", help="also write the raw notices to this file")
    args = ap.parse_args()
    if not args.terms and not args.cpv:
        ap.error("give --terms, --cpv or both")

    parts = ['FT ~ "%s"' % t.replace('"', "") for t in args.terms]
    if args.cpv:
        parts.append("classification-cpv IN (%s)" % " ".join(args.cpv))
    country = ("buyer-country = %s" % args.countries[0]) if len(args.countries) == 1 else "buyer-country IN (%s)" % " ".join(args.countries)
    query = "(%s) AND %s AND publication-date >= %s" % (" OR ".join(parts), country, args.since)
    notices = search(query)
    if args.open_only:
        notices = [n for n in notices
                   if first(n.get("notice-type")).startswith(("cn", "pin"))
                   and not (args.after and deadline(n) and deadline(n) < args.after)]
    out = sys.stdout.buffer
    for n in notices:
        line = " | ".join([
            first(n.get("publication-number")), first(n.get("notice-type")), first(n.get("buyer-country")),
            first(n.get("buyer-name"))[:50], first(n.get("notice-title"))[:160],
            first(n.get("deadline-receipt-tender-date-lot"))[:10], first(n.get("deadline-receipt-request-date-lot"))[:10],
            first(n.get("estimated-value-lot"))])
        out.write((line + "\n").encode("utf-8"))
        if args.criteria:
            for text in criteria(first(n.get("publication-number"))) or ["(selection criteria only in the tender documents)"]:
                out.write(("    - " + text[:600] + "\n").encode("utf-8"))
    out.write(("%d notices\n" % len(notices)).encode("utf-8"))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(notices, fh, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
