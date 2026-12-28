"""talks to musicbrainz, a free public database of artists. no claude in here."""

import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

import requests

BASE_URL = "https://musicbrainz.org/ws/2"
SECONDS_BETWEEN_REQUESTS = 1.1  # their limit is 1 a second, so leave a little room
MAX_TRIES = 12  # when they're busy some requests still get through, so keep asking
LONGEST_WAIT = 5  # seconds between tries, unless they ask for more
MAX_RESULTS = 10


class MusicBrainzDown(Exception):
    """the site gave no usable answer. claude can't fix that, so the case stops."""


class NotFound(MusicBrainzDown):
    """musicbrainz answered, and it doesn't have this."""


class MusicBrainz:
    def __init__(self, contact=None, cache_file="cache/musicbrainz.json"):
        contact = contact or os.environ.get("MUSICBRAINZ_CONTACT")
        if not contact:
            raise RuntimeError("set MUSICBRAINZ_CONTACT in .env (an email or a url)")
        self.headers = {"User-Agent": f"artist-detective/0.1 ( {contact} )"}
        self.last_request = None
        # answers we already have, so a second run never asks the same thing again
        self.cache_file = Path(cache_file)
        self.cache = {}
        if self.cache_file.exists():
            self.cache = json.loads(self.cache_file.read_text(encoding="utf-8"))

    def _wait_for_turn(self):
        if self.last_request is not None:
            elapsed = time.monotonic() - self.last_request
            if elapsed < SECONDS_BETWEEN_REQUESTS:
                time.sleep(SECONDS_BETWEEN_REQUESTS - elapsed)
        self.last_request = time.monotonic()

    def _get(self, path, params):
        key = json.dumps([path, params], sort_keys=True)
        if key not in self.cache:
            self.cache[key] = self._download(path, params)
            self.cache_file.parent.mkdir(parents=True, exist_ok=True)
            self.cache_file.write_text(json.dumps(self.cache), encoding="utf-8")
        return self.cache[key]

    def _download(self, path, params):
        for attempt in range(1, MAX_TRIES + 1):
            self._wait_for_turn()
            asked_wait = 0
            try:
                response = requests.get(
                    f"{BASE_URL}/{path}",
                    params={**params, "fmt": "json"},
                    headers=self.headers,
                    timeout=15,
                )
                status = response.status_code
                if status == 200:
                    return response.json()
            except requests.RequestException as error:
                # timed out, dropped the connection, or sent half an answer
                problem = f"no good reply ({type(error).__name__})"
            else:
                if status == 404:
                    raise NotFound("musicbrainz: not found (404)")
                if status != 429 and status < 500:
                    # our question was wrong (like a 400), so asking again won't help
                    raise MusicBrainzDown(f"musicbrainz: refused the request ({status})")
                # 429 and 5xx are trouble that can pass. the zone says who is over the
                # limit: "global" and "search" mean their servers, anything else means us
                zone = response.headers.get("X-RateLimit-Zone", "none")
                problem = f"busy ({status}, zone: {zone})"
                retry_after = response.headers.get("Retry-After", "")
                asked_wait = int(retry_after) if retry_after.isdigit() else 0
            print(f"musicbrainz: {problem}, try {attempt} of {MAX_TRIES}", file=sys.stderr)
            if attempt < MAX_TRIES:
                time.sleep(max(asked_wait, min(attempt, LONGEST_WAIT)))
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

    def artists_with_link(self, link):
        """the artists whose musicbrainz entry lists this web page."""
        for spelling in _spellings(link):
            try:
                data = self._get("url", {"resource": spelling, "inc": "artist-rels"})
            except NotFound:
                continue
            artists = [r["artist"] for r in data.get("relations", []) if "artist" in r]
            return [_basics(artist) for artist in artists]
        return []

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


def _spellings(link):
    """musicbrainz only finds a page by its exact address, so try the likely versions."""
    page = urlsplit(link)
    site = f"https://{page.netloc}"
    plain = site + page.path.rstrip("/")
    spellings = [link, plain, plain + "/"]
    if page.netloc.endswith(".bandcamp.com"):
        spellings.append(site + "/")  # an album page, but artists are listed by the front page
    return list(dict.fromkeys(spellings))  # same order, no repeats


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
