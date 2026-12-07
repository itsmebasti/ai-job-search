# Search contexts

Copy to `documents/search_contexts.md` (ignored by git) or let `/worklist setup` write it
from a conversation. The three search commands read it before they search.

The candidate profile itself stays where `/setup` puts it (`CLAUDE.md` and
`.claude/skills/job-application-assistant/01-candidate-profile.md`). This file only adds
what differs per context.

## 1. Employment (`/scrape`, `/rank`)

- Salary: target figure, floor, and the single figure to enter in a form field
- Places: remote regions, offices within daily reach, cities acceptable for hybrid and on what terms
- Priority order when ranking (for example: local first, then fit, then pay)

## 2. Freelance (`/freelance`)

- Hourly or daily rate: asking rate and floor, per kind of project if they differ
- Availability: from when, hours per week, on-site share accepted
- Contracting: own name or through a company; whether agency projects that only accept
  employed staff or only a service provider are in scope
- Portals to search
- Project list or profile document to attach, and its path
- Minimum fit score worth an application

## 3. Company projects (`/tenders`)

- Company: name, seat, legal form, size
- What it sells: services, products, typical project size
- Team: where the profiles are (folder or link) and who can take which role
- References it may name, and in which fields they are (a reference from another field
  does not count for a tender in this one)
- Regions and languages: countries to search, languages offers can be written in
- Smallest team a contract must carry (single-person roles go to the freelance context)
- Limits: largest contract it can carry, whether bidding consortia and subcontracting are options
- Who decides and who signs an offer
- Local network worth using before any tender: chambers, clusters, communities, former clients
