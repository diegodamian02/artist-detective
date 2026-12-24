"""shows you each pick and asks yes or no. only a yes marks it approved.

acts with no pick but a page found on the web are listed at the end.

python review.py
"""

from case import NO_LINK, NOT_SURE
from match import load_results, save_results


def describe(result):
    note = f" ({result['artist_note']})" if result["artist_note"] else ""
    return (
        f"\n{result['act']}, {result['date']} at {result['venue']}\n"
        f"pick: {result['artist_name']}{note}\n"
        f"https://musicbrainz.org/artist/{result['artist_id']}\n"
        f"web page: {result['link']}\n"
        f"tied by: {result['tie']}\n"
        f"why: {result['evidence']}\n"
    )


def pages_without_a_pick(results):
    """probably not on musicbrainz, but the agent found a page for the act."""
    return [
        f"{result['act']}: {result['link']}"
        for result in results.values()
        if result["status"] == NOT_SURE and result["link"] != NO_LINK
    ]


def review(results, ask=input, save=save_results):
    waiting = [result for result in results.values() if result["status"] == "to review"]
    for result in waiting:
        print(describe(result))
        reply = ""
        while reply not in ("y", "n", "s", "q"):
            reply = ask("right artist? y = yes, n = no, s = skip for now, q = quit: ")
            reply = reply.strip().lower()
        if reply == "q":
            break
        if reply != "s":
            result["status"] = "approved" if reply == "y" else "rejected"
            save(results)


if __name__ == "__main__":
    results = load_results()
    review(results)
    pages = pages_without_a_pick(results)
    if pages:
        print("\nno musicbrainz pick, but these pages turned up:", *pages, sep="\n")
    statuses = [result["status"] for result in results.values()]
    for status in ("approved", "rejected", "to review", "not sure", "error"):
        print(f"{status:9}  {statuses.count(status)}")
