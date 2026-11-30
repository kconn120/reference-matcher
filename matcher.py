#!/usr/bin/env python3
"""
Reference Matcher

Matches a sales reference request to the best-fit customer advocates.

Two passes:
  1. Guardrails remove anyone who shouldn't be asked right now
     (at their ask limit, red health, open escalation, format not offered).
  2. Scoring ranks everyone left by how well they fit the request,
     with the prospect's main concern weighted highest.

Usage:
  python matcher.py data/sample_request.json
  python matcher.py data/sample_request.json --top 5 --today 2026-11-28
  python matcher.py data/sample_request.json --json

Standard library only. No installs needed.
"""

import argparse
import csv
import json
import sys
from datetime import date, datetime
from pathlib import Path

HERE = Path(__file__).parent


def load_config(path=HERE / "config.json"):
    with open(path) as f:
        return json.load(f)


def split_list(value):
    return [v.strip().lower() for v in value.split(";") if v.strip()]


def load_advocates(path=HERE / "data" / "advocates.csv"):
    advocates = []
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            row["products"] = split_list(row["products"])
            row["use_cases"] = split_list(row["use_cases"])
            row["formats"] = split_list(row["formats"])
            row["quarterly_ask_limit"] = int(row["quarterly_ask_limit"])
            row["asks_this_quarter"] = int(row["asks_this_quarter"])
            row["last_ask_date"] = datetime.strptime(row["last_ask_date"], "%Y-%m-%d").date()
            row["industry"] = row["industry"].lower()
            row["region"] = row["region"].lower()
            row["health"] = row["health"].lower()
            row["open_escalation"] = row["open_escalation"].strip().lower() == "yes"
            advocates.append(row)
    return advocates


def guardrail_reasons(adv, request, config):
    """Return a list of reasons this advocate can't be asked. Empty list means OK."""
    reasons = []
    if adv["asks_this_quarter"] >= adv["quarterly_ask_limit"]:
        reasons.append(
            f"at their ask limit ({adv['asks_this_quarter']}/{adv['quarterly_ask_limit']} this quarter)"
        )
    if adv["health"] in config["exclude_health"]:
        reasons.append(f"health is {adv['health']}")
    if config["exclude_open_escalation"] and adv["open_escalation"]:
        reasons.append("open escalation")
    if request["format"].lower() not in adv["formats"]:
        reasons.append(f"doesn't offer format '{request['format']}'")
    return reasons


def score(adv, request, config, today):
    """Return (score, list of human-readable reasons)."""
    w = config["weights"]
    bands = config["size_bands"]
    total = 0
    why = []

    concern = request["concern"].lower()
    if concern in adv["use_cases"]:
        total += w["concern_match"]
        why.append(f"can speak to {concern}")

    wanted = [p.lower() for p in request["products"]]
    overlap = [p for p in wanted if p in adv["products"]]
    if wanted and overlap:
        pts = round(w["product_overlap"] * len(overlap) / len(wanted))
        total += pts
        why.append(f"uses {', '.join(overlap)}")

    if adv["industry"] == request["industry"].lower():
        total += w["industry_match"]
        why.append(f"same industry ({adv['industry']})")

    if request["employee_band"] in bands and adv["employee_band"] in bands:
        gap = abs(bands.index(request["employee_band"]) - bands.index(adv["employee_band"]))
        if gap == 0:
            total += w["size_exact"]
            why.append("same company size")
        elif gap == 1:
            total += w["size_adjacent"]
            why.append("similar company size")

    if adv["region"] == request.get("region", "").lower():
        total += w["region_match"]
        why.append("same region")

    if adv["asks_this_quarter"] == 0:
        total += w["unused_this_quarter_bonus"]
        why.append("not asked yet this quarter")

    days_since = (today - adv["last_ask_date"]).days
    if days_since < config["cooldown_days"]:
        total += w["recent_ask_penalty"]
        why.append(f"asked {days_since} days ago (cooldown)")

    if adv["health"] == "yellow":
        why.append("health is yellow, check with CSM first")

    return total, why


def match(request, advocates, config, today, top=3):
    ranked, excluded = [], []
    for adv in advocates:
        blocked = guardrail_reasons(adv, request, config)
        if blocked:
            excluded.append({"advocate": adv, "reasons": blocked})
            continue
        pts, why = score(adv, request, config, today)
        ranked.append({"advocate": adv, "score": pts, "reasons": why})
    ranked.sort(key=lambda r: (-r["score"], r["advocate"]["asks_this_quarter"]))
    return ranked[:top], ranked[top : top + 1], excluded


def print_report(request, picks, backup, excluded):
    print(f"\nReference request for {request.get('prospect', 'prospect')}")
    print(
        f"  {request['industry']} | {request['employee_band']} employees | "
        f"concern: {request['concern']} | format: {request['format']}\n"
    )
    if not picks:
        print("No eligible references. See exclusions below.\n")
    for i, r in enumerate(picks, 1):
        a = r["advocate"]
        print(f"{i}. {a['name']}, {a['title']} at {a['company']}  (score {r['score']})")
        for reason in r["reasons"]:
            print(f"     - {reason}")
    if backup:
        a = backup[0]["advocate"]
        print(f"\nBackup: {a['name']} at {a['company']} (score {backup[0]['score']})")
    print(f"\nExcluded ({len(excluded)}):")
    for e in excluded:
        a = e["advocate"]
        print(f"  - {a['name']} ({a['company']}): {'; '.join(e['reasons'])}")
    print()


def to_json(picks, backup, excluded):
    def slim(a):
        return {k: a[k] for k in ("advocate_id", "name", "title", "company")}

    return json.dumps(
        {
            "picks": [{**slim(r["advocate"]), "score": r["score"], "reasons": r["reasons"]} for r in picks],
            "backup": [{**slim(r["advocate"]), "score": r["score"]} for r in backup],
            "excluded": [{**slim(e["advocate"]), "reasons": e["reasons"]} for e in excluded],
        },
        indent=2,
    )


def main(argv=None):
    p = argparse.ArgumentParser(description="Match a reference request to customer advocates.")
    p.add_argument("request", help="Path to a request JSON file")
    p.add_argument("--advocates", default=str(HERE / "data" / "advocates.csv"))
    p.add_argument("--config", default=str(HERE / "config.json"))
    p.add_argument("--top", type=int, default=3)
    p.add_argument("--today", help="YYYY-MM-DD (defaults to today)")
    p.add_argument("--json", action="store_true", help="Print JSON instead of a report")
    args = p.parse_args(argv)

    with open(args.request) as f:
        request = json.load(f)
    config = load_config(args.config)
    advocates = load_advocates(args.advocates)
    today = datetime.strptime(args.today, "%Y-%m-%d").date() if args.today else date.today()

    picks, backup, excluded = match(request, advocates, config, today, args.top)
    if args.json:
        print(to_json(picks, backup, excluded))
    else:
        print_report(request, picks, backup, excluded)
    return 0


if __name__ == "__main__":
    sys.exit(main())
