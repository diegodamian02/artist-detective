"""shows you what the agent found and asks yes or no. nothing is approved without your yes.

python review.py

first the picks, then the web pages it found for acts with no pick.
"""

from case import NO_LINK, NOT_SURE
from match import load_results, save_results


def describe_pick(result):
    note = f" ({result['artist_note']})" if result["artist_note"] else ""
    return (
        f"\n{result['act']}, {result['date']} at {result['venue']}\n"
        f"pick: {result['artist_name']}{note}\n"
        f"https://musicbrainz.org/artist/{result['artist_id']}\n"
        f"web page: {result['link']}\n"
        f"tied by: {result['tie']}\n"
        f"why: {result['evidence']}\n"
    )


def describe_page(result):
    return (
        f"\n{result['act']}, {result['date']} at {result['venue']}\n"
        f"no pick, but it found this page: {result['link']}\n"
        f"why: {result['evidence']}\n"
    )


def needs_page_check(result):
    return (
        result["status"] == NOT_SURE
        and result["link"] != NO_LINK
        and "page_status" not in result
    )


def ask_all(results, waiting, describe, question, field, ask, save):
    """ask about each one and save your answer in field. false means you quit."""
    for result in waiting:
        print(describe(result))
        reply = ""
        while reply not in ("y", "n", "s", "q"):
            reply = ask(f"{question} y = yes, n = no, s = skip for now, q = quit: ")
            reply = reply.strip().lower()
        if reply == "q":
            return False
        if reply != "s":
            result[field] = "approved" if reply == "y" else "rejected"
            save(results)
    return True


def review(results, ask=input, save=save_results):
    picks = [result for result in results.values() if result["status"] == "to review"]
    pages = [result for result in results.values() if needs_page_check(result)]
    # a page gets its own field, so an act with no pick still counts as "not sure"
    if ask_all(results, picks, describe_pick, "right artist?", "status", ask, save):
        question = "is this the act's own page?"
        ask_all(results, pages, describe_page, question, "page_status", ask, save)


if __name__ == "__main__":
    results = load_results()
    review(results)
    statuses = [result["status"] for result in results.values()]
    for status in ("approved", "rejected", "to review", "not sure", "error"):
        print(f"{status:9}  {statuses.count(status)}")
    page_statuses = [result.get("page_status") for result in results.values()]
    print(f"pages approved  {page_statuses.count('approved')}")
    print(f"pages rejected  {page_statuses.count('rejected')}")
