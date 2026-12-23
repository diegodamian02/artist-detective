"""last.fm lookup with made-up answers. no key, no internet."""

import pytest
import requests

import lastfm


@pytest.fixture
def answer(monkeypatch):
    """makes last.fm answer with whatever the test puts in."""
    monkeypatch.setenv("LASTFM_API_KEY", "SECRET")

    def set_answer(body):
        def get(url, params, timeout):
            if isinstance(body, Exception):
                raise body
            response = requests.Response()
            response.json = lambda: body
            return response

        monkeypatch.setattr(lastfm.requests, "get", get)

    return set_answer


def test_describes_a_page_without_its_text(answer):
    answer({
        "artist": {
            "url": "https://www.last.fm/music/Test",
            "tags": {"tag": [{"name": "jazz"}]},
            "bio": {"content": "plays organ"},
        }
    })  # fmt: skip
    line = lastfm.describe(lastfm.get_artist("id-1"))
    assert line == "https://www.last.fm/music/Test  tags: 1, bio: 11 characters"


def test_survives_an_empty_page(answer):
    answer({"artist": {"url": "https://www.last.fm/music/Test", "tags": ""}})
    assert "tags: 0, bio: 0" in lastfm.describe(lastfm.get_artist("id-1"))


def test_a_refused_key_says_why(answer):
    answer({"error": 33, "message": "Pro Required"})
    with pytest.raises(lastfm.LastfmError, match="33: Pro Required"):
        lastfm.get_artist("id-1")


def test_the_key_never_shows_up_in_an_error(answer):
    answer(requests.ConnectionError("failed: /2.0/?api_key=SECRET"))
    with pytest.raises(lastfm.LastfmError) as caught:
        lastfm.get_artist("id-1")
    assert "SECRET" not in str(caught.value)
