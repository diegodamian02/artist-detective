"""free tests: a scripted stand-in replaces claude, so no key and no cost."""

import json
from types import SimpleNamespace as NS

import pytest

from agent import MAX_STEPS, Detective
from case import Case

USAGE = NS(input_tokens=100, output_tokens=10, server_tool_use=None)
SHOW = {"act": "Test Person", "venue": "Test Room"}


class FakeMusicBrainz:
    def search_artists(self, name):
        return {"total_found": 1, "artists": [{"id": "id-1", "name": name}]}

    def get_artist(self, artist_id):
        return {"id": artist_id, "genres": ["jazz"]}


def text(words):
    return NS(stop_reason="end_turn", usage=USAGE, content=[NS(type="text", text=words)])


def tools(*calls):
    blocks = [NS(type="tool_use", id=f"t{i}", name=n, input=a) for i, (n, a) in enumerate(calls)]
    return NS(stop_reason="tool_use", usage=USAGE, content=blocks)


def detective_with(*responses):
    script = iter(responses)
    client = NS(messages=NS(create=lambda **kw: next(script)))
    return Detective(Case(SHOW, FakeMusicBrainz()), client=client)


SEARCH = ("search_artists", {"name": "Test Person"})
CHICAGO = {"evidence": "both from chicago", "tie": "city", "role": "the act"}
ANSWER = ("submit_answer", {"artist_id": "id-1", **CHICAGO})


def test_works_a_case_from_start_to_answer():
    detective = detective_with(
        tools(("get_show", {}), SEARCH),
        tools(("get_artist", {"artist_id": "id-1"})),
        tools(ANSWER),
    )
    assert detective.solve()["artist_id"] == "id-1"
    results = detective.messages[2]["content"]
    assert [r["tool_use_id"] for r in results] == ["t0", "t1"]
    assert json.loads(results[0]["content"]) == SHOW
    assert (detective.input_tokens, detective.output_tokens) == (300, 30)


def test_made_up_id_goes_back_as_an_error_and_claude_can_recover():
    detective = detective_with(tools(ANSWER), tools(SEARCH), tools(ANSWER))
    assert detective.solve()["artist_id"] == "id-1"
    assert detective.messages[2]["content"][0]["is_error"] is True
    assert [entry["failed"] for entry in detective.tool_log] == [True, False, False]


def test_talking_without_answering_gets_a_nudge():
    not_sure = ("submit_answer", {**ANSWER[1], "artist_id": "not sure"})
    detective = detective_with(text("probably the organist"), tools(not_sure))
    assert detective.solve()["artist_id"] == "not sure"


def test_endless_tool_calls_are_stopped():
    detective = detective_with(*[tools(("get_show", {}))] * (MAX_STEPS + 5))
    with pytest.raises(RuntimeError):
        detective.solve()


def test_a_cut_off_reply_is_an_error_not_an_answer():
    cut_off = NS(stop_reason="max_tokens", usage=USAGE, content=[])
    with pytest.raises(RuntimeError):
        detective_with(cut_off).solve()


def test_a_tool_that_is_not_on_the_list_is_refused():
    detective = detective_with(tools(("_check_id", {"artist_id": "id-1"})), tools(SEARCH), tools(ANSWER))
    detective.solve()
    assert [entry["failed"] for entry in detective.tool_log] == [True, False, False]
