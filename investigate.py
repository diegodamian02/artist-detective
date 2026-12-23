"""runs the agent on one act and writes down everything: answer, steps, tokens, cost."""

import anthropic

from agent import MODEL, Detective
from case import Case
from musicbrainz import MusicBrainzDown

# dollars per million tokens (in, out), from claude's pricing page on dec 23 2026.
# haiku costs more for prompts over 100,000 tokens, which is far bigger than ours.
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-6": (2.00, 10.00),
    "claude-opus-5-6": (4.00, 20.00),
}


def cost(model, input_tokens, output_tokens):
    price_in, price_out = PRICES[model]
    return (input_tokens * price_in + output_tokens * price_out) / 1_000_000


def investigate(show_id, act_id, book, musicbrainz, client=None):
    detective = Detective(Case(book.get_show(show_id, act_id), musicbrainz), client=client)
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
        "cost": cost(MODEL, detective.input_tokens, detective.output_tokens),
    }
