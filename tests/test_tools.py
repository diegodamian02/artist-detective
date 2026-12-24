"""everything here runs offline. the artists are made up."""

import pytest
import requests

import musicbrainz
from case import Case, ToolError
from musicbrainz import MAX_TRIES, MusicBrainz, MusicBrainzDown

SHOW = {"act": "Test Person", "venue": "Test Room"}
SEARCH = {
    "count": 40,
    "artists": [
        {
            "id": "id-1",
            "name": "Test Person",
            "type": "Person",
            "disambiguation": "jazz organist",
            "area": {"name": "Chicago"},
            "life-span": {"begin": "1960"},
            "score": 100,
        },
        {"id": "id-2", "name": "Test Person"},
    ],
}
ARTIST = {
    **SEARCH["artists"][0],
    "aliases": [{"name": "T. Person"}],
    "genres": [{"name": "jazz"}],
    "release-groups": [{"title": "Some Album", "first-release-date": "1999-05-01"}],
    "relations": [
        {"type": "member of band", "artist": {"name": "Test Trio"}},
        {"type": "streaming", "url": {"resource": "https://open.spotify.com/artist/x"}},
        {"type": "official homepage", "url": {"resource": "https://example.com"}},
    ],
}


TROUBLE = {
    "timeout": requests.ReadTimeout(),
    "dropped": requests.ConnectionError(),
    "half an answer": requests.exceptions.ChunkedEncodingError(),
    "not json": requests.JSONDecodeError("bad", "", 0),
}


class FakeWeb:
    """stands in for the internet and the clock, and writes down each request."""

    def __init__(self):
        self.now = 100.0
        self.calls = []
        self.statuses = []
        self.headers = {}

    def get(self, url, params, headers, timeout):
        self.calls.append({"at": self.now, "url": url, "params": params, "headers": headers})
        status = self.statuses.pop(0) if self.statuses else 200
        if status in TROUBLE:
            raise TROUBLE[status]
        response = requests.Response()
        response.status_code = status
        response.headers.update(self.headers)
        body = SEARCH if url.endswith("/artist") else ARTIST
        response.json = lambda: body
        return response

    def sleep(self, seconds):
        self.now += seconds


@pytest.fixture
def web(monkeypatch):
    fake = FakeWeb()
    monkeypatch.setattr(musicbrainz.requests, "get", fake.get)
    monkeypatch.setattr(musicbrainz.time, "sleep", fake.sleep)
    monkeypatch.setattr(musicbrainz.time, "monotonic", lambda: fake.now)
    return fake


@pytest.fixture
def case(web, tmp_path):
    return Case(SHOW, MusicBrainz(contact="test", cache_file=tmp_path / "cache.json"))


def test_get_show_returns_the_show_of_this_case(case):
    assert case.get_show() == SHOW


def test_needs_a_contact(monkeypatch):
    monkeypatch.delenv("MUSICBRAINZ_CONTACT", raising=False)
    with pytest.raises(RuntimeError):
        MusicBrainz()


def test_requests_are_over_a_second_apart_even_across_cases(web, tmp_path):
    shared = MusicBrainz(contact="test", cache_file=tmp_path / "cache.json")
    for name in ["one", "two", "three"]:
        Case(SHOW, shared).search_artists(name)
    times = [call["at"] for call in web.calls]
    assert all(b - a > 1 for a, b in zip(times, times[1:]))


@pytest.mark.parametrize("trouble", [503, 504, 502, 500, 429, *TROUBLE])
def test_tries_again_after_trouble(web, case, trouble):
    web.statuses = [trouble, 200]
    assert case.search_artists("test person")["total_found"] == 40
    assert web.calls[1]["at"] - web.calls[0]["at"] > 1


def test_waits_a_bit_longer_each_time_then_gives_up(web, case):
    web.statuses = [503] * MAX_TRIES
    with pytest.raises(MusicBrainzDown):
        case.search_artists("test person")
    times = [call["at"] for call in web.calls]
    gaps = [round(b - a, 1) for a, b in zip(times, times[1:])]
    assert gaps == [1.1, 2, 3, 4] + [5] * (MAX_TRIES - 5)


def test_a_wrong_question_is_not_asked_again(web, case):
    web.statuses = [404]
    with pytest.raises(MusicBrainzDown):
        case.search_artists("test person")
    assert len(web.calls) == 1


def test_waits_as_long_as_they_ask(web, case):
    web.statuses = [503, 200]
    web.headers = {"Retry-After": "20"}
    case.search_artists("test person")
    assert web.calls[1]["at"] - web.calls[0]["at"] == 20


def test_never_asks_the_same_thing_twice(web, tmp_path):
    cache_file = tmp_path / "cache.json"
    first = MusicBrainz(contact="test", cache_file=cache_file).search_artists("test person")
    again = MusicBrainz(contact="test", cache_file=cache_file).search_artists("test person")
    assert first == again
    assert len(web.calls) == 1


def test_search_keeps_the_clues_and_survives_missing_ones(case):
    first, second = case.search_artists("test person")["artists"]
    assert (first["note"], first["area"]) == ("jazz organist", "Chicago")
    assert second["area"] is None


def test_get_artist_details_leave_out_spotify(case):
    case.search_artists("test person")
    artist = case.get_artist("id-1")
    assert artist["releases"] == [{"title": "Some Album", "year": "1999"}]
    assert artist["related_artists"] == [{"relation": "member of band", "name": "Test Trio"}]
    assert artist["links"] == ["https://example.com"]


def test_accepts_an_id_from_a_search(case):
    case.search_artists("test person")
    case.submit_answer("id-1", "plays organ in chicago", "city")
    assert case.answer["artist_id"] == "id-1"


def test_rejects_an_id_that_was_never_searched(web, case):
    with pytest.raises(ToolError):
        case.submit_answer("id-1", "i just know it", "city")
    with pytest.raises(ToolError):
        case.get_artist("id-1")
    assert case.answer is None
    assert web.calls == []


def test_ids_do_not_carry_over_to_the_next_case(web, tmp_path):
    shared = MusicBrainz(contact="test", cache_file=tmp_path / "cache.json")
    Case(SHOW, shared).search_artists("test person")
    with pytest.raises(ToolError):
        Case(SHOW, shared).submit_answer("id-1", "saw it in another case", "city")


def test_not_sure_is_always_allowed_but_needs_a_reason(case):
    with pytest.raises(ToolError):
        case.submit_answer("not sure", " ", "none")
    case.submit_answer("not sure", "two artists fit", "none")
    assert case.answer["artist_id"] == "not sure"


@pytest.mark.parametrize("tie", ["none", "genre"])
def test_a_name_and_a_genre_are_not_enough_to_pick(case, tie):
    case.search_artists("test person")
    with pytest.raises(ToolError):
        case.submit_answer("id-1", "the only one with that name, and the genre fits", tie)
    assert case.answer is None
    case.submit_answer("not sure", "nothing ties them to this show", tie)
    assert case.answer["artist_id"] == "not sure"


def test_citation_tags_are_removed_from_the_evidence(case):
    case.submit_answer("not sure", 'a page says <cite index="1-1">chicago dj</cite>', "none")
    assert case.answer["evidence"] == "a page says chicago dj"
