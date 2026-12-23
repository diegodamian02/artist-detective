"""last.fm lookup by musicbrainz id. not part of the agent yet, until we know its rules allow it.

python lastfm.py <musicbrainz id> <musicbrainz id> ...

checks the key and shows whether each id gets its own page. it prints sizes, never the text.
"""

import os
import sys
import time

import requests
from dotenv import load_dotenv

URL = "https://ws.audioscrobbler.com/2.0/"


class LastfmError(Exception):
    pass


def get_artist(artist_id):
    """last.fm's page for one musicbrainz id."""
    params = {
        "method": "artist.getinfo",
        "mbid": artist_id,
        "api_key": os.environ["LASTFM_API_KEY"],
        "format": "json",
    }
    try:
        data = requests.get(URL, params=params, timeout=30).json()
    except requests.RequestException as error:
        # the real error can show the web address, and the key is in it
        raise LastfmError(f"no answer ({type(error).__name__})") from None
    if "error" in data:
        raise LastfmError(f"error {data['error']}: {data.get('message')}")
    return data["artist"]


def describe(artist):
    tags = artist.get("tags") or {}
    bio = artist.get("bio") or {}
    return (
        f"{artist['url']}  tags: {len(tags.get('tag', []))}, "
        f"bio: {len(bio.get('content', ''))} characters"
    )


if __name__ == "__main__":
    load_dotenv()
    if not os.environ.get("LASTFM_API_KEY"):
        sys.exit("LASTFM_API_KEY is missing from .env")
    for artist_id in sys.argv[1:]:
        try:
            print(artist_id, describe(get_artist(artist_id)))
        except LastfmError as error:
            print(artist_id, error)
        time.sleep(1)
