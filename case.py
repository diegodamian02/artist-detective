"""one case = one act on one bill. remembers which artist ids a search returned."""

NOT_SURE = "not sure"


class ToolError(Exception):
    """a mistake claude can fix. the loop sends the message back to it."""


class Case:
    def __init__(self, show, musicbrainz):
        self.show = show
        self.musicbrainz = musicbrainz
        self.seen_ids = set()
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

    def submit_answer(self, artist_id, evidence):
        if artist_id != NOT_SURE:
            self._check_id(artist_id)
        if not evidence.strip():
            raise ToolError("evidence is empty. say what the answer is based on")
        self.answer = {"artist_id": artist_id, "evidence": evidence}
        return "answer saved"

    def _check_id(self, artist_id):
        if artist_id not in self.seen_ids:
            raise ToolError(
                f"{artist_id!r} did not come from a search in this case. "
                f"use an id from search_artists, or submit {NOT_SURE!r}"
            )
