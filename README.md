# artist detective

an agent that works out which real artist is playing a show, or says "not sure".

many acts share a name. claude gets one act on one chicago bill, looks up clues on musicbrainz, and answers with an artist id and its evidence. the code rejects any id or link that didn't come from a search.

**status:** the agent and its offline tests are written. it hasn't been scored yet.

## files

- `case.py`: one act on one bill. keeps the ids and links seen in searches and checks the answer against them
- `musicbrainz.py`: search and lookup, at most one request a second. keeps every answer in `cache/`
- `shows.py`: reads the show data
- `agent.py`: the prompt, the tools and the loop. web search is off unless you add `--web`
- `investigate.py`: runs one act and records the answer, steps, tokens and cost
- `score.py`: runs the agent on hand-labeled acts, counts right, wrong and not sure, and adds up the cost
- `match.py`: runs the agent on the site's upcoming unmatched acts. picks up where it left off
- `review.py`: shows each pick and asks a person yes or no
- `lastfm.py`: checks a last.fm key. the agent does not use last.fm
- `test_act_hashes.json`: the labeled test acts as hashes, so `match.py` can skip them

## run it

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest                    # free: no api key, no internet
cp .env.example .env      # then fill it in
python agent.py <show id> <act id>          # add --web to allow up to 3 web searches
```

the show data is private and isn't in this repo.
