"""a made-up week file, in the same shape as the real ones."""

import json

import pytest

from shows import ShowBook

WEEK = {
    "shows": [
        {
            "id": "show-1",
            "venueId": "test-room",
            "date": "2027-01-01",
            "title": "Test Person with Other Act",
            "artistIds": ["test-person", "other-act"],
            "genres": ["jazz"],
            "about": "An organ player from Chicago.",
            "playerTitles": ["Test Person - Organ Song", "Spotify Embed: SECRET"],
            "spotifyLinks": {"test-person": "SECRET"},
        },
        {
            "id": "show-2",
            "venueId": "test-room",
            "date": "2027-01-02",
            "title": "Other Act",
            "artistIds": ["other-act"],
            "genres": [],
        },
    ],
    "artists": [
        {
            "id": "test-person",
            "name": "Test Person",
            "blurb": "SECRET",
            "facts": [{"text": "SECRET", "sourceUrl": "SECRET"}],
            "musicbrainzId": "SECRET",
            "spotifyUrl": "SECRET",
            "genres": ["SECRET"],
        },
        {"id": "other-act", "name": "Other Act"},
    ],
}
VENUES = [{"id": "test-room", "name": "Test Room", "neighborhood": "Uptown"}]


@pytest.fixture
def book(tmp_path):
    (tmp_path / "weeks").mkdir()
    (tmp_path / "weeks" / "2026-12-28.json").write_text(json.dumps(WEEK))
    (tmp_path / "venues.json").write_text(json.dumps(VENUES))
    return ShowBook(tmp_path)


def test_gives_the_clues(book):
    show = book.get_show("show-1", "test-person")
    assert show["act"] == "Test Person"
    assert show["venue"] == "Test Room"
    assert show["others_on_the_bill"] == ["Other Act"]
    assert show["venue_write_up"] == "An organ player from Chicago."
    assert show["songs_on_venue_page"] == ["Test Person - Organ Song"]


def test_the_sites_own_guesses_never_get_through(book):
    assert "SECRET" not in json.dumps(book.get_show("show-1", "test-person"))


def test_missing_clues_are_empty(book):
    show = book.get_show("show-2", "other-act")
    assert show["venue_write_up"] is None
    assert show["songs_on_venue_page"] == []


def test_act_must_be_on_the_bill(book):
    with pytest.raises(ValueError):
        book.get_show("show-2", "test-person")
