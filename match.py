"""runs the agent on the site's upcoming unmatched acts and saves what it finds.

python match.py        the next 10 acts
python match.py 50     the next 50
add --web to let the agent search the web

acts already done are skipped, and acts that hit an error get another try.
nothing goes to the site. you check every pick with review.py first.
"""

import argparse
import hashlib
import json
import os
from datetime import date
from pathlib import Path

from case import NOT_SURE
from investigate import investigate
from musicbrainz import MusicBrainz, MusicBrainzDown
from shows import ShowBook

RESULTS_FILE = Path("results/matches.json")
TEST_ACTS_FILE = Path("test_act_hashes.json")
FIRST_DAY = "2026-12-28"  # the labeled test acts come from the week before this
MAX_ERRORS_IN_A_ROW = 3


def load_results():
    if not RESULTS_FILE.exists():
        return {}
    return json.loads(RESULTS_FILE.read_text(encoding="utf-8"))


def save_results(results):
    RESULTS_FILE.parent.mkdir(exist_ok=True)
    text = json.dumps(results, indent=2, ensure_ascii=False)
    # write a new file, then swap it in, so stopping halfway can't break the old one
    new_file = RESULTS_FILE.with_suffix(".new")
    new_file.write_text(text, encoding="utf-8")
    new_file.replace(RESULTS_FILE)


def is_test_act(act_id, hashes):
    """the test acts are listed as hashes, so nobody reading the file learns which they are."""
    return hashlib.sha256(act_id.encode()).hexdigest() in hashes


def to_do(cases, results, test_hashes):
    """acts with no result yet, then the ones that hit an error."""
    cases = [case for case in cases if not is_test_act(case[1], test_hashes)]
    new = [case for case in cases if case[1] not in results]
    failed = [case for case in cases if results.get(case[1], {}).get("status") == "error"]
    return new + failed


def work(show_id, act_id, book, musicbrainz, client=None, web=False):
    result = investigate(show_id, act_id, book, musicbrainz, client, web)
    show = book.get_show(show_id, act_id)
    result.update({"act": show["act"], "date": show["date"], "venue": show["venue"]})
    if "error" not in result and result["artist_id"] != NOT_SURE:
        try:
            artist = musicbrainz.get_artist(result["artist_id"])
            result.update({"artist_name": artist["name"], "artist_note": artist["note"]})
        except MusicBrainzDown as error:
            result["error"] = str(error)
    if "error" in result:
        result["status"] = "error"
    elif result["artist_id"] == NOT_SURE:
        result["status"] = "not sure"
    else:
        result["status"] = "to review"
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("how_many", type=int, nargs="?", default=10)
    parser.add_argument("--web", action="store_true", help="let the agent search the web")
    args = parser.parse_args()
    test_hashes = set(json.loads(TEST_ACTS_FILE.read_text(encoding="utf-8")))
    book = ShowBook(os.environ["WOO_DATA_DIR"])
    musicbrainz = MusicBrainz()
    results = load_results()
    first_day = max(FIRST_DAY, date.today().isoformat())
    waiting = to_do(book.upcoming_unmatched(first_day), results, test_hashes)

    spent = 0
    errors_in_a_row = 0
    for show_id, act_id in waiting[: args.how_many]:
        result = work(show_id, act_id, book, musicbrainz, web=args.web)
        results[act_id] = result
        save_results(results)
        spent += result["cost"]
        print(f"{result['status']:9}  {result['act']}  ({result['date']}, {result['venue']})")
        errors_in_a_row = errors_in_a_row + 1 if result["status"] == "error" else 0
        if errors_in_a_row == MAX_ERRORS_IN_A_ROW:
            print(f"stopping, {errors_in_a_row} errors in a row. last one: {result['error']}")
            break

    left = len(to_do(book.upcoming_unmatched(first_day), results, test_hashes))
    to_review = sum(result["status"] == "to review" for result in results.values())
    print(f"\nthis run cost ${spent:.6f}. {left} acts left.")
    print(f"{to_review} picks to check: python review.py")
