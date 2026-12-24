"""matching and reviewing, with made-up acts and the fake claude."""

import hashlib
from types import SimpleNamespace as NS

import pytest
from test_agent import ANSWER, SEARCH, FakeMusicBrainz, tools
from test_shows import book  # noqa: F401  (a fixture)

import match
from match import to_do, work
from musicbrainz import MusicBrainzDown
from review import pages_without_a_pick, review

BOOK = NS(
    get_show=lambda show_id, act_id: {"act": "Test Person", "date": "2027-01-01", "venue": "Room"}
)
NOT_SURE = ("submit_answer", {"artist_id": "not sure", "evidence": "two fit", "tie": "none"})


class NamedMusicBrainz(FakeMusicBrainz):
    def get_artist(self, artist_id):
        return {"id": artist_id, "name": "Test Person", "note": "organist"}


def client_with(*responses):
    script = iter(responses)
    return NS(messages=NS(create=lambda **kw: next(script)))


def test_finds_only_unmatched_acts_from_the_first_day_on(book):  # noqa: F811
    book.unmatched = {"test-person", "other-act"}
    # other-act plays both nights. show-1 has a write-up, so that's the one to use
    assert book.upcoming_unmatched("2027-01-01") == [
        ("show-1", "other-act"),
        ("show-1", "test-person"),
    ]
    assert book.upcoming_unmatched("2027-01-02") == [("show-2", "other-act")]
    book.unmatched = {"other-act"}
    assert book.upcoming_unmatched("2027-01-01") == [("show-1", "other-act")]


def test_to_do_skips_test_acts_and_finished_ones_and_retries_errors():
    cases = [("s", name) for name in ("failed", "done", "test-act", "new")]
    results = {"failed": {"status": "error"}, "done": {"status": "not sure"}}
    hashes = {hashlib.sha256(b"test-act").hexdigest()}
    assert to_do(cases, results, hashes) == [("s", "new"), ("s", "failed")]


@pytest.mark.parametrize("answer, status", [(ANSWER, "to review"), (NOT_SURE, "not sure")])
def test_a_pick_waits_for_review_and_never_approves_itself(answer, status):
    client = client_with(tools(SEARCH), tools(answer))
    result = work("show-1", "test-person", BOOK, NamedMusicBrainz(), client)
    assert result["status"] == status


def test_an_outage_is_an_error():
    class Down:
        def search_artists(self, name):
            raise MusicBrainzDown("busy")

    result = work("show-1", "test-person", BOOK, Down(), client_with(tools(SEARCH)))
    assert result["status"] == "error"


def test_results_survive_saving(tmp_path, monkeypatch):
    monkeypatch.setattr(match, "RESULTS_FILE", tmp_path / "results" / "matches.json")
    assert match.load_results() == {}
    match.save_results({"a": {"status": "approved"}})
    assert match.load_results() == {"a": {"status": "approved"}}


def test_review_saves_each_yes_or_no():
    pick = {
        "act": "A", "date": "2027-01-01", "venue": "Room", "artist_name": "A",
        "artist_note": None, "artist_id": "id-1", "evidence": "x", "tie": "city", "link": "none", "status": "to review",
    }  # fmt: skip
    results = {name: dict(pick) for name in ("one", "two", "three", "four")}
    results["five"] = {"status": "not sure"}
    replies = iter(["y", "what?", "n", "s", "q"])
    review(results, ask=lambda question: next(replies), save=lambda r: None)
    assert [r["status"] for r in results.values()] == [
        "approved", "rejected", "to review", "to review", "not sure",
    ]  # fmt: skip


def test_pages_found_without_a_pick_are_listed():
    results = {
        "a": {"act": "A", "status": "not sure", "link": "https://a.example"},
        "b": {"act": "B", "status": "not sure", "link": "none"},
        "c": {"act": "C", "status": "to review", "link": "https://c.example"},
        "d": {"act": "D", "status": "error"},
    }
    assert pages_without_a_pick(results) == ["A: https://a.example"]
