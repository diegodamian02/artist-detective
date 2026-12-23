"""runs the agent on labeled acts and scores it. the scoring is plain code, no ai.

python score.py labels/tune.json
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path

import anthropic

from agent import MODEL, SYSTEM, Detective
from case import NOT_SURE, Case
from musicbrainz import MusicBrainz, MusicBrainzDown
from shows import ShowBook

# dollars per million tokens (in, out), from claude's pricing page on dec 23 2026.
# haiku costs more for prompts over 100,000 tokens, which is far bigger than ours.
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-6": (2.00, 10.00),
    "claude-opus-5-6": (4.00, 20.00),
}


def grade(label, answer):
    """label is what diego said, answer is what the agent said."""
    if answer == label:
        return "right"  # also when both say "not sure"
    if answer == NOT_SURE:
        return "not sure"  # there was a real artist and the agent didn't pick
    return "wrong"  # it named an artist and that artist is not the label


def cost(model, input_tokens, output_tokens):
    price_in, price_out = PRICES[model]
    return (input_tokens * price_in + output_tokens * price_out) / 1_000_000


def run_one(label, book, musicbrainz, client=None):
    show = book.get_show(label["show_id"], label["act_id"])
    detective = Detective(Case(show, musicbrainz), client=client)
    try:
        answer = detective.solve()
        outcome = {"grade": grade(label["answer"], answer["artist_id"]), **answer}
    except (MusicBrainzDown, RuntimeError, anthropic.APIError) as error:
        # a crash is not a "not sure". it gets its own count, so it can't hide.
        outcome = {"grade": "error", "error": str(error)}
    return {
        "act_id": label["act_id"],
        "show_id": label["show_id"],
        "label": label["answer"],
        **outcome,
        "steps": detective.tool_log,
        "input_tokens": detective.input_tokens,
        "output_tokens": detective.output_tokens,
        "cost": cost(MODEL, detective.input_tokens, detective.output_tokens),
    }


def summarize(results):
    grades = [result["grade"] for result in results]
    total_cost = sum(result["cost"] for result in results)
    return {
        "acts": len(results),
        **{name: grades.count(name) for name in ("right", "wrong", "not sure", "error")},
        "total_cost": total_cost,
        "cost_per_act": total_cost / len(results),
    }


if __name__ == "__main__":
    labels_file = Path(sys.argv[1])
    labels = json.loads(labels_file.read_text(encoding="utf-8"))
    book = ShowBook(os.environ["WOO_DATA_DIR"])
    musicbrainz = MusicBrainz()
    started = datetime.now()
    run_file = Path("runs") / f"{started:%Y-%m-%d-%H%M%S}-{labels_file.stem}.json"
    run_file.parent.mkdir(exist_ok=True)

    results = []
    for label in labels:
        result = run_one(label, book, musicbrainz)
        results.append(result)
        print(f"{result['grade']:9} {result['act_id']}")
        # the model and prompt are saved too, so a before and after shows what changed.
        # saved after every act, so a crash can't lose the ones already paid for
        run = {
            "started": started.isoformat(timespec="seconds"),
            "labels": labels_file.name,
            "model": MODEL,
            "prompt": SYSTEM,
            "summary": summarize(results),
            "results": results,
        }
        run_file.write_text(json.dumps(run, indent=2, ensure_ascii=False), encoding="utf-8")

    print(json.dumps(run["summary"], indent=2))
    print(f"saved to {run_file}")
