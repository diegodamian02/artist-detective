"""runs the agent on one act and writes down everything: answer, steps, tokens, cost."""

import anthropic

from agent import MODEL, Detective
from case import Case
from musicbrainz import MusicBrainzDown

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
    case = Case(book.get_show(show_id, act_id), musicbrainz)
    detective = Detective(case, client=client, web=web)
    try:
        outcome = detective.solve()
    except (MusicBrainzDown, RuntimeError, anthropic.APIError) as error:
        # a crash is not a "not sure", so it never gets an answer
        outcome = {"error": str(error)}
    return {
        "act_id": act_id,
        "show_id": show_id,
        **outcome,
        "steps": detective.tool_log,
        "input_tokens": detective.input_tokens,
        "output_tokens": detective.output_tokens,
        "web_searches": detective.web_searches,
        "cost": sum(cost(MODEL, *call) for call in detective.calls),
    }
