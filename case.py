"""one case = one act on one bill. remembers which ids and links the searches returned."""

import re

NOT_SURE = "not sure"
NO_LINK = "none"

# what can tie an artist to a show, besides the name and the genre
TIES = {
    "city": "the artist is from Chicago, or from the hometown a source gives for this act",
    "venue": "a page clearly about this artist, not just the name, mentions this show or venue",
    "people": "the artist is linked to someone else on this bill, or to a bandmate a source names",
    "release": "a song or album a source gives for this act is also on MusicBrainz for the artist",
}
NO_TIE = "none"

# what the picked artist is to the act on the bill. only the first one is a match
THE_ACT = "the act"
ROLES = {
    THE_ACT: "the artist is who the bill names, maybe under an alias or a fuller name. "
    "if the bill is an event title with a featured artist, the featured artist counts",
    "part of the act": "a member or the leader of the act, not the whole band or duo",
    "covered by the act": "the act plays this artist's music, like a tribute or an album night",
    "something else": "a party or event that shares the name, or the answer is 'not sure'",
}


class ToolError(Exception):
    """a mistake claude can fix. the loop sends the message back to it."""


class Case:
    def __init__(self, show, musicbrainz):
        self.show = show
        self.musicbrainz = musicbrainz
        self.seen_ids = set()
        self.seen_links = set()  # filled by the agent when a web search comes back
        self.answer = None

    def get_show(self):
        return self.show

    def search_artists(self, name):
        if not name.strip():
            raise ToolError("name is empty")
        results = self.musicbrainz.search_artists(name)
        self.seen_ids.update(artist["id"] for artist in results["artists"])
        return results

    def get_artist(self, artist_id):
        self._check_id(artist_id)
        return self.musicbrainz.get_artist(artist_id)

    def search_by_link(self, link):
        """which artists musicbrainz lists this page for. their ids can be picked too."""
        self._check_link(link)
        artists = self.musicbrainz.artists_with_link(link)
        self.seen_ids.update(artist["id"] for artist in artists)
        return {"artists": artists}

    def submit_answer(self, artist_id, evidence, tie, role, link=NO_LINK):
        if artist_id != NOT_SURE:
            self._check_id(artist_id)
            if role != THE_ACT:
                raise ToolError(
                    f"you said this artist is {role!r}, so it isn't who the bill names. "
                    f"look for {THE_ACT} itself, or submit {NOT_SURE!r}"
                )
            if tie not in TIES:
                raise ToolError(
                    "a name and a genre are not enough to pick an artist. "
                    f"find something that ties them to this show, or submit {NOT_SURE!r}"
                )
        if not evidence.strip():
            raise ToolError("evidence is empty. say what the answer is based on")
        if link != NO_LINK:
            self._check_link(link)
        # after a web search, claude sometimes leaves citation tags in its text
        evidence = re.sub(r"</?cite[^>]*>", "", evidence)
        self.answer = {
            "artist_id": artist_id, "evidence": evidence, "tie": tie, "role": role, "link": link,
        }  # fmt: skip
        return "answer saved"

    def _check_id(self, artist_id):
        if artist_id not in self.seen_ids:
            raise ToolError(
                f"{artist_id!r} did not come from a search in this case. "
                f"use an id from search_artists, or submit {NOT_SURE!r}"
            )

    def _check_link(self, link):
        if link not in self.seen_links:
            raise ToolError(
                f"{link!r} did not come from a web search in this case. "
                f"copy a link exactly as a search returned it, or use {NO_LINK!r}"
            )
