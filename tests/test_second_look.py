"""the check on picks, with a scripted claude. nothing here touches the internet."""

from types import SimpleNamespace as NS

import pytest
from test_agent import ANSWER, SEARCH, SHOW, FakeMusicBrainz, tools
from test_web import client_with, web_answer

from investigate import cost, investigate
from recheck import recheck_pages, recheck_picks

PICK = {**ANSWER[1], "link": "none"}
BOOK = NS(get_show=lambda show_id, act_id: SHOW)


def verdict(word):
    return tools(("submit_verdict", {"verdict": word, "reason": "looked for another one"}))


def run(*responses):
    client = client_with(*responses)
    return investigate("s", "a", BOOK, FakeMusicBrainz(), client, web=True), client


def test_a_pick_that_holds_stays():
    result, _ = run(tools(SEARCH), tools(("submit_answer", PICK)), verdict("holds"))
    assert result["artist_id"] == "id-1"
    assert result["evidence"] == PICK["evidence"]


@pytest.mark.parametrize("word", ["wrong", "unclear"])
def test_a_pick_that_does_not_hold_becomes_not_sure(word):
    result, _ = run(tools(SEARCH), tools(("submit_answer", PICK)), verdict(word))
    assert result["artist_id"] == "not sure"
    assert result["turned_down"]["artist_id"] == "id-1"


def test_the_second_look_starts_fresh_and_its_cost_is_counted():
    result, client = run(tools(SEARCH), tools(("submit_answer", PICK)), verdict("holds"))
    messages = client.calls[2]["messages"]
    assert len(messages) == 1
    assert PICK["evidence"] in messages[0]["content"]
    assert result["cost"] == pytest.approx(cost("claude-haiku-5-5", 300, 30))


def test_not_sure_gets_no_second_look():
    result, client = run(tools(web_answer("none")))
    assert len(client.calls) == 1
    assert "second_look" not in result


def test_recheck_compares_with_the_reviews():
    reviewed = {
        "good": {"act_id": "good", "show_id": "s", "status": "approved", **PICK},
        "bad": {"act_id": "bad", "show_id": "s", "status": "rejected", **PICK},
        "none": {"act_id": "none", "show_id": "s", "status": "not sure", **PICK},
    }
    client = client_with(verdict("holds"), verdict("wrong"))
    rows = list(recheck_picks(reviewed, BOOK, FakeMusicBrainz(), client))
    assert [(row["review"], row["verdict"]) for row in rows] == [
        ("approved", "holds"),
        ("rejected", "wrong"),
    ]


def test_recheck_looks_up_pages_of_acts_with_no_pick():
    results = {
        "a": {"act_id": "a", "act": "A", "status": "not sure", "link": "https://a.example/"},
        "b": {"act_id": "b", "act": "B", "status": "not sure", "link": "none"},
    }
    musicbrainz = NS(artists_with_link=lambda link: [{"id": "id-1", "name": "A"}])
    rows = list(recheck_pages(results, musicbrainz))
    assert rows == [{"act_id": "a", "act": "A", "link": "https://a.example/",
                     "artists": [{"id": "id-1", "name": "A"}]}]  # fmt: skip
