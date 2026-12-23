# artist detective

an agent that works out which real artist is playing a show, or says "not sure".

many acts share a name. claude gets one act on one chicago bill, looks up clues on musicbrainz, and answers with an artist id and its evidence. the code rejects any id that didn't come from a search.

**status:** the agent and its offline tests are written. it hasn't been scored yet.

## files

- `case.py`: one act on one bill. keeps the ids seen in searches and checks every id against them
- `musicbrainz.py`: search and lookup, at most one request a second. keeps every answer in `cache/`
- `shows.py`: reads the show data
- `agent.py`: the prompt, the four tools and the loop
- `score.py`: runs the agent on hand-labeled acts, counts right, wrong and not sure, and adds up the cost

## run it

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest                    # free: no api key, no internet
cp .env.example .env      # then fill it in
python agent.py <show id> <act id>
```

the show data is private and isn't in this repo.
