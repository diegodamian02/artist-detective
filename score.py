"""runs the agent on labeled acts and scores it. the scoring is plain code, no ai.

python score.py labels/tune.json          without web search
python score.py labels/tune.json --web    with it
"""

import argparse
import json
import os
from datetime import datetime
from pathlib import Path

from agent import MODEL, setup
from case import NOT_SURE
from investigate import investigate
from musicbrainz import MusicBrainz
from shows import ShowBook


def grade(label, answer):
    """label is what diego said, answer is what the agent said."""
    if answer == label:
        return "right"  # also when both say "not sure"
    if answer == NOT_SURE:
        return "not sure"  # there was a real artist and the agent didn't pick
    return "wrong"  # it named an artist and that artist is not the label


def run_one(label, book, musicbrainz, client=None, web=False):
    result = investigate(label["show_id"], label["act_id"], book, musicbrainz, client, web)
    # errors get their own count, so they can't hide as a "not sure"
    result["grade"] = (
        "error" if "error" in result else grade(label["answer"], result["artist_id"])
    )
    return {**result, "label": label["answer"]}


def summarize(results):
    grades = [result["grade"] for result in results]
    total_cost = sum(result["cost"] for result in results)
    return {
        "acts": len(results),
        **{name: grades.count(name) for name in ("right", "wrong", "not sure", "error")},
        # the bar to beat: what you'd get right by never picking anyone
        "right_if_always_not_sure": sum(result["label"] == NOT_SURE for result in results),
        "total_cost": total_cost,
        "cost_per_act": total_cost / len(results),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("labels_file", type=Path)
    parser.add_argument("--web", action="store_true", help="let the agent search the web")
    args = parser.parse_args()
    labels_file = args.labels_file
    labels = json.loads(labels_file.read_text(encoding="utf-8"))
    book = ShowBook(os.environ["WOO_DATA_DIR"])
    musicbrainz = MusicBrainz()
    started = datetime.now()
    run_file = Path("runs") / f"{started:%Y-%m-%d-%H%M%S}-{labels_file.stem}{'-web' * args.web}.json"
    run_file.parent.mkdir(exist_ok=True)

    results = []
    for label in labels:
        result = run_one(label, book, musicbrainz, web=args.web)
        results.append(result)
        print(f"{result['grade']:9} {result['act_id']}")
        if result["grade"] != "right":
            print("  label: ", result["label"])
            print("  answer:", result.get("artist_id", "none"))
            print("  why:   ", result.get("evidence") or result.get("error"))
        # the model and prompt are saved too, so a before and after shows what changed.
        # saved after every act, so a crash can't lose the ones already paid for
        run = {
            "started": started.isoformat(timespec="seconds"),
            "labels": labels_file.name,
            "model": MODEL,
            "web": args.web,
            "prompt": setup(args.web)[0],
            "summary": summarize(results),
            "results": results,
        }
        run_file.write_text(json.dumps(run, indent=2, ensure_ascii=False), encoding="utf-8")

    print(json.dumps(run["summary"], indent=2))
    print(f"saved to {run_file}")
