"""talks to musicbrainz, a free public database of artists. no claude in here."""

import os
import time

import requests

BASE_URL = "https://musicbrainz.org/ws/2"
SECONDS_BETWEEN_REQUESTS = 1.1  # their limit is 1 a second, so leave a little room
MAX_TRIES = 5
MAX_RESULTS = 10


class MusicBrainzDown(Exception):
    """the site is not answering. claude can't fix that, so the run stops."""


class MusicBrainz:
    def __init__(self, contact=None):
        contact = contact or os.environ.get("MUSICBRAINZ_CONTACT")
        if not contact:
            raise RuntimeError("set MUSICBRAINZ_CONTACT in .env (an email or a url)")
        self.headers = {"User-Agent": f"artist-detective/0.1 ( {contact} )"}
        self.last_request = None

    def _wait_for_turn(self):
        if self.last_request is not None:
            elapsed = time.monotonic() - self.last_request
            if elapsed < SECONDS_BETWEEN_REQUESTS:
                time.sleep(SECONDS_BETWEEN_REQUESTS - elapsed)
        self.last_request = time.monotonic()

    def _get(self, path, params):
        for attempt in range(MAX_TRIES):
            if attempt:
                time.sleep(2**attempt)  # they're busy: wait 2, 4, 8, then 16 seconds
            self._wait_for_turn()
            try:
                response = requests.get(
                    f"{BASE_URL}/{path}",
                    params={**params, "fmt": "json"},
                    headers=self.headers,
                    timeout=30,
                )
            except (requests.Timeout, requests.ConnectionError) as error:
                problem = f"no reply ({type(error).__name__})"
                continue
            if response.status_code == 503:  # 503 means busy, or slow down
                problem = "busy (503)"
                continue
            response.raise_for_status()
            return response.json()
        raise MusicBrainzDown(f"musicbrainz: {problem}, after {MAX_TRIES} tries")

    def search_artists(self, name):
        # dismax=true makes musicbrainz treat the name as plain text, so AC/DC or
        # "who?" can't be read as search commands
        data = self._get(
            "artist", {"query": name, "dismax": "true", "limit": MAX_RESULTS}
        )
        return {
            "total_found": data["count"],
            "artists": [_basics(artist) for artist in data["artists"]],
        }

    def get_artist(self, artist_id):
        data = self._get(
            f"artist/{artist_id}",
            {"inc": "aliases genres release-groups artist-rels url-rels"},
        )
        relations = data.get("relations", [])
        return {
            **_basics(data),
            "id": artist_id,
            "aliases": [a["name"] for a in data.get("aliases", [])],
            "genres": [g["name"] for g in data.get("genres", [])],
            "releases": [
                {"title": r["title"], "year": (r.get("first-release-date") or "")[:4]}
                for r in data.get("release-groups", [])
            ],
            "related_artists": [
                {"relation": r["type"], "name": r["artist"]["name"]}
                for r in relations
                if "artist" in r
            ],
            "links": [
                r["url"]["resource"]
                for r in relations
                if "url" in r and "spotify" not in r["url"]["resource"]
            ],
        }


def _basics(artist):
    """keep only the fields that help tell two artists apart."""
    life = artist.get("life-span") or {}
    return {
        "id": artist["id"],
        "name": artist["name"],
        "type": artist.get("type"),
        "note": artist.get("disambiguation"),
        "area": (artist.get("area") or {}).get("name"),
        "from": (artist.get("begin-area") or {}).get("name"),
        "began": life.get("begin"),
        "ended": life.get("end"),
    }
