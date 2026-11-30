# Reference Matcher

A small tool that matches a sales reference request to the best-fit customer advocates, while protecting advocates from being over-asked.

Think of it as a matchmaker with manners. It finds the customer who best fits the prospect's situation, and it won't call anyone who's already said "that's enough for this quarter."

> All advocates and companies in this repo are invented.

## The problem it solves

Reference requests usually go wrong in one of two ways:

1. **The match is only skin deep.** Same industry, completely different problem. A prospect worried about a painful data migration doesn't need to hear from a customer whose migration was simple.
2. **The same happy customers get asked over and over.** Your best advocates burn out, and their goodwill runs dry right when you need it.

## How it works

```mermaid
flowchart TD
    R[Sales request<br/>industry, size, products,<br/>main concern, format] --> G{Guardrails}
    P[Advocate pool] --> G
    G -- at ask limit / red health /<br/>open escalation / wrong format --> X[Excluded, with reason]
    G -- eligible --> S[Score fit]
    S --> T[Top 3 + backup,<br/>each with reasons]
```

### Step 1: Guardrails (yes or no)

An advocate is removed if any of these are true:

| Rule | Why |
|---|---|
| They've used their quarterly ask limit | Advocates choose this when they opt in. Honor it. |
| Account health is red | Don't send a struggling customer to talk to a prospect |
| There's an open escalation | Same reason |
| They don't offer the requested format | Some people will give a quote but won't take a call |

### Step 2: Fit score (0 to 100)

| Signal | Points | Why it's weighted this way |
|---|---|---|
| Can speak to the prospect's main concern | 35 | This is what wins deals, so it matters most |
| Uses the same products | up to 25 | Split evenly across the products in the deal |
| Same industry | 20 | Helps, but less than solving the same problem |
| Same company size | 10 (5 if one band away) | Scale changes the experience |
| Same region | 5 | Nice to have |
| Not asked yet this quarter | +5 | Spreads asks across the pool |
| Asked in the last 30 days | -15 | Gives recent advocates a break |

All weights live in `config.json`, so a team can tune them without touching code.

## Try it

You need Python 3.8 or newer. Nothing to install.

```bash
python matcher.py data/sample_request.json --today 2026-11-28
```

Sample output:

```
Reference request for Example Health System
  healthcare | 1001-5000 employees | concern: migration | format: call

1. Priya Raman, VP of Operations at Northwind Health Partners  (score 100)
     - can speak to migration
     - uses core, analytics
     - same industry (healthcare)
     - same company size
     - same region
     - not asked yet this quarter
2. Sofia Rossi, Director of Patient Access at Lakeside Medical Group  (score 90)
...
Excluded (5):
  - Elena Fischer (Lumen Credit Union): at their ask limit (2/2 this quarter)
  - Diego Santos (Meridian Retail): open escalation
...
```

Other options:

```bash
python matcher.py data/sample_request.json --top 5      # more picks
python matcher.py data/sample_request.json --json       # machine-readable output
python -m unittest discover -s tests                     # run the tests
```

## Using your own data

1. Export your reference pool to a CSV with the same columns as `data/advocates.csv`.
2. Copy `data/sample_request.json` and fill in the new request.
3. Run `python matcher.py your_request.json --advocates your_pool.csv`.

Lists inside a cell (products, use cases, formats) are separated with semicolons.

## Where this came from

I built a customer reference program from scratch, including choosing the reference platform, writing the rules of engagement, and matching references to sales requests. Advocates set their own ask limits when they opted in, and the platform tracked capacity and use. The program filled 80% of reference requests, most within 48 hours.

This repo is a portfolio version of that matching logic, written so anyone can read it and adapt it. It is not the code of any commercial platform.

## Ideas for what's next

- Pull the pool directly from a CRM export
- Log every match so you can see which references show up in deals that close
- Send the advocate an automatic heads-up before the rep reaches out

## License

MIT
