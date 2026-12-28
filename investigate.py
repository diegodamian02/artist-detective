"""runs the agent on one act and writes down everything: answer, steps, tokens, cost."""

import anthropic

from agent import MODEL, Detective
from case import NO_LINK, NO_TIE, NOT_SURE, Case
from musicbrainz import MusicBrainzDown
from second_look import SecondLook

# dollars per million tokens (in, out), from claude's pricing page on dec 23 2026.
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-6": (2.00, 10.00),
    "claude-opus-5-6": (4.00, 20.00),
}
LONG_PROMPT = 100_000
LONG_PRICES = {"claude-haiku-5-5": (0.50, 2.50)}  # haiku charges more past that size
PRICE_PER_WEB_SEARCH = 10 / 1000  # ten dollars per thousand


def cost(model, input_tokens, output_tokens, web_searches=0):
    """dollars for one call to claude."""
    prices = LONG_PRICES if input_tokens > LONG_PROMPT and model in LONG_PRICES else PRICES
    price_in, price_out = prices[model]
    tokens = (input_tokens * price_in + output_tokens * price_out) / 1_000_000
    return tokens + web_searches * PRICE_PER_WEB_SEARCH


def investigate(show_id, act_id, book, musicbrainz, client=None, web=False):
    show = book.get_show(show_id, act_id)
    workers = [Detective(Case(show, musicbrainz), client=client, web=web)]
    try:
        outcome = workers[0].solve()
        if web and outcome["artist_id"] != NOT_SURE:
            workers.append(SecondLook(show, musicbrainz, outcome, client=client))
            outcome = settle(outcome, workers[1].solve())
    except (MusicBrainzDown, RuntimeError, anthropic.APIError) as error:
        # a crash is not a "not sure", so it never gets an answer
        outcome = {"error": str(error)}
    return {
        "act_id": act_id,
        "show_id": show_id,
        **outcome,
        "steps": [step for worker in workers for step in worker.tool_log],
        "input_tokens": sum(worker.input_tokens for worker in workers),
        "output_tokens": sum(worker.output_tokens for worker in workers),
        "web_searches": sum(worker.web_searches for worker in workers),
        "cost": sum(cost(MODEL, *call) for worker in workers for call in worker.calls),
    }


def settle(pick, second_look):
    """a pick only stays if the second look says it holds."""
    if second_look["verdict"] == "holds":
        return {**pick, "second_look": second_look}
    return {
        "artist_id": NOT_SURE,
        "evidence": f"second look ({second_look['verdict']}): {second_look['reason']}",
        "tie": NO_TIE,
        "role": "something else",
        "link": NO_LINK,  # the page went with the pick, so it can be the wrong act's too
        "turned_down": pick,  # kept, so a person can see what was dropped and why
        "second_look": second_look,
    }
