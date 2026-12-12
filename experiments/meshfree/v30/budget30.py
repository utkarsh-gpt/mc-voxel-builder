"""round 30 budget: Utkarsh, 2026-12-11: "add a 2$ more budget". One hard cap of $2.00 over ALL paid calls of round 30 (fal sheets
and redraws booked in v19/fal_ledger.jsonl, Sonnet list calls logged in v18/llm_ledger.jsonl; list calls are logged as if paid).
Spend = (ledger totals now) - (ledger totals when round 30 started, frozen in budget30.json). A call is refused when spend + its
price would pass the cap. Checked by mass18.ask before a list call and by new19.book before a sheet/redraw.
usage: python budget30.py   -> prints the round-30 spend and what is left"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__)); MF = os.path.dirname(HERE)
CAP = 2.00
LEDGERS = {"llm": f"{MF}/v18/llm_ledger.jsonl", "fal": f"{MF}/v19/fal_ledger.jsonl"}
BASE = {"llm": 2.8153, "fal": 0.4000, "at": "2026-12-11 (ledgers as pushed in 54bbea8)"}   # v18 llm 65 rows; v19 fal 5 rows


def total(p):
    return round(sum(json.loads(l)["usd"] for l in open(p) if l.strip()), 4) if os.path.exists(p) else 0.0


def spent():
    return round(sum(total(p) - BASE[k] for k, p in LEDGERS.items()), 4)


def check(usd, what):
    """raise before a paid call that would pass the round-30 cap"""
    s = spent()
    if s + usd > CAP + 1e-9:
        raise RuntimeError(f"round-30 budget: {what} (${usd:.3f}) would bring the round to ${s + usd:.3f} > ${CAP:.2f} cap (spent ${s:.4f})")
    return s


if __name__ == "__main__":
    print({k: total(p) for k, p in LEDGERS.items()}, "round-30 spent", spent(), "of", CAP, "left", round(CAP - spent(), 4))
