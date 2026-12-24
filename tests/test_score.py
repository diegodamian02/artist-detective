"""checks the grading itself, with made-up acts and the fake claude."""

from types import SimpleNamespace as NS

import pytest
from test_agent import ANSWER, SEARCH, FakeMusicBrainz, tools

from agent import MODEL
from investigate import PRICES, cost
from musicbrainz import MusicBrainzDown
from score import grade, run_one, summarize

LABEL = {"act_id": "test-person", "show_id": "show-1", "answer": "id-1"}
BOOK = NS(get_show=lambda show_id, act_id: {"act": "Test Person"})


def client_with(*responses):
    script = iter(responses)
    return NS(messages=NS(create=lambda **kw: next(script)))


@pytest.mark.parametrize(
    "label, answer, expected",
    [
        ("id-1", "id-1", "right"),
        ("not sure", "not sure", "right"),
        ("id-1", "not sure", "not sure"),
        ("id-1", "id-2", "wrong"),
        ("not sure", "id-1", "wrong"),
    ],
)
def test_grade(label, answer, expected):
    assert grade(label, answer) == expected


def test_cost_matches_the_price_list():
    assert cost("claude-haiku-5-5", 100_000, 10_000) == pytest.approx(0.015)
    assert cost("claude-haiku-5-5", 100_001, 10_000) == pytest.approx(0.0750005)
    assert cost("claude-opus-5-6", 1_000_000, 1_000_000) == pytest.approx(24)
    assert MODEL in PRICES


def test_a_solved_act_is_graded_and_priced():
    client = client_with(tools(SEARCH), tools(ANSWER))
    result = run_one(LABEL, BOOK, FakeMusicBrainz(), client=client)
    assert result["grade"] == "right"
    assert result["evidence"]
    assert result["cost"] == pytest.approx(cost(MODEL, 200, 20))


def test_a_crash_is_an_error_and_its_cost_still_counts():
    class DownMusicBrainz:
        def search_artists(self, name):
            raise MusicBrainzDown("busy")

    result = run_one(LABEL, BOOK, DownMusicBrainz(), client=client_with(tools(SEARCH)))
    assert result["grade"] == "error"
    assert result["cost"] > 0


def test_summary_adds_up():
    grades = ["right", "right", "wrong", "not sure", "error"]
    answers = ["not sure", "id-1", "not sure", "id-2", "id-3"]
    summary = summarize(
        [{"grade": g, "cost": 0.5, "label": a} for g, a in zip(grades, answers)]
    )
    assert summary == {
        "acts": 5,
        "right": 2,
        "wrong": 1,
        "not sure": 1,
        "error": 1,
        "right_if_always_not_sure": 2,
        "total_cost": 2.5,
        "cost_per_act": 0.5,
    }
