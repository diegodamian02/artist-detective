"""reads the shows saved by whatsthewoo. only reads, never writes."""

import json
from pathlib import Path


class ShowBook:
    def __init__(self, data_dir):
        data_dir = Path(data_dir)
        venues = json.loads((data_dir / "venues.json").read_text(encoding="utf-8"))
        self.venues = {venue["id"]: venue for venue in venues}
        self.shows = {}
        self.names = {}
        for path in sorted((data_dir / "weeks").glob("*.json")):
            week = json.loads(path.read_text(encoding="utf-8"))
            self.shows.update({show["id"]: show for show in week["shows"]})
            self.names.update({act["id"]: act["name"] for act in week["artists"]})

    def get_show(self, show_id, act_id):
        """the clues for one act on one bill.

        lists each field by hand on purpose. the site's own guesses about the act
        (bio, links, musicbrainz id) stay out, because those can be the wrong person.
        """
        show = self.shows[show_id]
        if act_id not in show["artistIds"]:
            raise ValueError(f"{act_id} is not on the bill of {show_id}")
        venue = self.venues[show["venueId"]]
        return {
            "act": self.names[act_id],
            "show_title": show["title"],
            "date": show["date"],
            "venue": venue["name"],
            "neighborhood": venue["neighborhood"],
            "city": "Chicago",
            "genres": show["genres"],
            "others_on_the_bill": [
                self.names[other] for other in show["artistIds"] if other != act_id
            ],
            "venue_write_up": show.get("about"),
        }
