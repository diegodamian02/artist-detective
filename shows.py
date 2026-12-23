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
        matched, unmatched = set(), set()
        for path in sorted((data_dir / "weeks").glob("*.json")):
            week = json.loads(path.read_text(encoding="utf-8"))
            self.shows.update({show["id"]: show for show in week["shows"]})
            for act in week["artists"]:
                self.names[act["id"]] = act["name"]
                reason = act.get("skipped", {}).get("reason")
                if reason is None:
                    matched.add(act["id"])
                elif reason != "event-name":  # "polka night" is not an act
                    unmatched.add(act["id"])
        # matched in any week means matched, that's the site's own rule
        self.unmatched = unmatched - matched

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
            # titles of the songs and videos on the venue's page. they can belong to
            # anyone on the bill. spotify's own titles stay out, like all its data
            "songs_on_venue_page": [
                title for title in show.get("playerTitles", []) if "spotify" not in title.lower()
            ],
        }

    def upcoming_unmatched(self, first_day):
        """(show id, act id) for each act the site couldn't match, soonest first.

        an act with several shows is worked once, on a show with a write-up if it has one.
        """
        best = {}
        for show in self.shows.values():
            if show["date"] < first_day or show.get("status") == "cancelled":
                continue
            rank = (not show.get("about"), show["date"], show["id"])
            for act_id in show["artistIds"]:
                if act_id in self.unmatched and (act_id not in best or rank < best[act_id]):
                    best[act_id] = rank
        by_date = sorted(best.items(), key=lambda item: (item[1][1], item[0]))
        return [(rank[2], act_id) for act_id, rank in by_date]
