"""tries the page lookup and the second look on acts that were already reviewed.

python recheck.py           pages only, free
python recheck.py --picks   picks too, which calls claude

it reads detective.json, the reviewed results kept next to the show data.

it changes no result. it saves what it found in runs/, to compare with the reviews.
"""

import argparse
import json
import os
from collections import Counter
from datetime import datetime
from pathlib import Path

import anthropic

from agent import MODEL
from case import NO_LINK, NOT_SURE
from investigate import cost
from musicbrainz import MusicBrainz, MusicBrainzDown
from second_look import SecondLook
from shows import ShowBook


def recheck_pages(results, musicbrainz):
    """for acts with no pick: does musicbrainz list the page we found?"""
    for result in results.values():
        if result["status"] == NOT_SURE and result.get("link", NO_LINK) != NO_LINK:
            row = {key: result[key] for key in ("act_id", "act", "link")}
            try:
                yield {**row, "artists": musicbrainz.artists_with_link(result["link"])}
            except MusicBrainzDown as error:
                yield {**row, "artists": [], "error": str(error)}


def recheck_picks(results, book, musicbrainz, client=None):
    """for picks: does the second look agree with the review?"""
    for result in results.values():
        # a pick a person made by hand has no tie, so it isn't the agent's
        if result["status"] not in ("approved", "rejected") or result["tie"] == "none":
            continue
        row = {"act_id": result["act_id"], "review": result["status"]}
        look = None
        try:
            show = book.get_show(result["show_id"], result["act_id"])
            look = SecondLook(show, musicbrainz, result, client=client)
            row.update(look.solve())
        except KeyError:
            row["verdict"] = "error: the show is no longer listed"
        except (MusicBrainzDown, RuntimeError, anthropic.APIError) as error:
            row["verdict"] = f"error: {error}"
        row["cost"] = sum(cost(MODEL, *call) for call in look.calls) if look else 0
        row["steps"] = look.tool_log if look else []
        yield row


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--picks", action="store_true", help="check picks too (calls claude)")
    args = parser.parse_args()
    data_dir = Path(os.environ["WOO_DATA_DIR"])
    results = json.loads((data_dir / "detective.json").read_text(encoding="utf-8"))
    musicbrainz = MusicBrainz()

    pages = []
    for row in recheck_pages(results, musicbrainz):
        pages.append(row)
        if "error" in row:
            print(f"{row['act']}: {row['error']}")
        for artist in row["artists"]:
            print(f"{row['act']}  {row['link']}  ->  {artist['name']}  {artist['id']}")
    known = sum(bool(row["artists"]) for row in pages)
    print(f"\nmusicbrainz knows {known} of {len(pages)} pages\n")

    picks = []
    if args.picks:
        book = ShowBook(data_dir)
        for row in recheck_picks(results, book, musicbrainz):
            picks.append(row)
            print(f"review: {row['review']:9} second look: {row['verdict']:8} {row['act_id']}")
        print()
        for (review, verdict), count in Counter(
            (row["review"], row["verdict"]) for row in picks
        ).items():
            print(f"{review}, second look says {verdict}: {count}")
        print(f"cost ${sum(row['cost'] for row in picks):.6f}")

    out = Path("runs") / f"{datetime.now():%Y-%m-%d-%H%M%S}-recheck.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"pages": pages, "picks": picks}, indent=2, ensure_ascii=False))
    print(f"saved {out}")
