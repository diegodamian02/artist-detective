# artist detective

an agent that works out which real artist is playing a show, or says "not sure".

my site, [whatsthewoo.com](https://whatsthewoo.com), lists live music in chicago. many acts share a name, so matching by name alone goes wrong. chris foreman, the jazz organist at the green mill, once got the bio of the madness guitarist. when i started this, 263 of the site's 1,203 acts had no confirmed match.

**the rule behind everything here: a wrong match is worse than "not sure".**

## how it works

claude gets one act on one bill and works the case with a few tools:

1. `get_show`: the venue, date, genre, others on the bill and the venue's write-up
2. `search_artists` and `get_artist`: candidates from [musicbrainz](https://musicbrainz.org)
3. `web_search`: up to 3 searches, only when switched on with `--web`
4. `submit_answer`: an artist id or "not sure", with the evidence

i wrote the tool loop directly on the anthropic sdk, with no agent framework. the model is claude haiku 5.5.

## what keeps it honest

- the code rejects any artist id that didn't come from a search in the same case. same for links.
- the agent never sees my site's own guesses, because those can be the wrong person.
- a crash is counted as an error, never as "not sure".
- a person approves every pick before it's used.

## one real case

chris foreman at the green mill:

| | answer | cost |
|---|---|---|
| without web search | not sure | $0.001266 |
| with web search | the organist | $0.0137377 |

musicbrainz had an organist with a 2015 album but no city. a web page about a chicago organist who plays the green mill listed the same album, and that tied the two together.

## results

i labeled 10 acts by hand before seeing any of the agent's answers. i used 6 to improve it and kept 4 hidden for one final run. the scoring is plain code. most of the right answers are "not sure", so the table includes an agent that never picks anyone.

| | right | wrong | not sure | total cost |
|---|---|---|---|---|
| 6 tuning acts: always "not sure" | 5 of 6 | 0 | 1 | $0 |
| 6 tuning acts: first run, no web search | 5 of 6 | 1 | 0 | $0.0073726 |
| 6 tuning acts: first run, web search | 5 of 6 | 1 | 0 | $0.0942526 |
| 6 tuning acts: final version | TODO | TODO | TODO | TODO |
| 4 hidden acts: always "not sure" | TODO | 0 | TODO | $0 |
| 4 hidden acts: final version | TODO | TODO | TODO | TODO |

here, "not sure" counts only the times there was a real artist and it didn't pick one.

**what it got wrong and what i changed:** TODO

## limits

- 10 acts from one week is a small test. it shows what kind of mistakes the agent makes, not how accurate it is overall.
- an act that isn't on musicbrainz can only end as "not sure". with web search on, the agent also saves the act's page if it finds one.

## what i tried and dropped

last.fm. even when asked by musicbrainz id, it gave the same page for two different chris foremans.

## run it

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest                    # free: no api key, no internet
cp .env.example .env      # then fill it in
python agent.py <show id> <act id> --web
```

the show data is private and isn't in this repo, so only the tests run without it.

## files

- `agent.py`: the prompt, the tools and the loop
- `case.py`: one act on one bill. checks every id and link against what the searches returned
- `musicbrainz.py`: search and lookup, at most one request a second, with retries and a cache
- `shows.py`: reads the show data
- `investigate.py`: runs one act and records the answer, steps, tokens and cost
- `score.py`: runs the agent on hand-labeled acts and grades it
- `match.py`: runs the agent on upcoming acts with no match, and picks up where it left off
- `review.py`: shows each pick and asks a person yes or no
- `test_act_hashes.json`: the labeled acts as hashes, so `match.py` skips them

built with help from claude code.
