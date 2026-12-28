# artist detective

an agent that works out which real artist is playing a show, or says "not sure".

my site, [whatsthewoo.com](https://whatsthewoo.com), lists live music in chicago. many acts share a name, so matching by name alone goes wrong. chris foreman, the jazz organist at the green mill, once got the bio of the madness guitarist. when i started this, 263 of the site's 1,203 acts had no confirmed match.

**the rule behind everything here: a wrong match is worse than "not sure".**

## how it works

claude gets one act on one bill and works the case with a few tools:

1. `get_show`: the venue, date, genre, others on the bill and the venue's write-up
2. `search_artists` and `get_artist`: candidates from [musicbrainz](https://musicbrainz.org)
3. `web_search`: up to 3 searches, only when switched on with `--web`
4. `search_by_link`: which artist musicbrainz lists a web page for, also only with `--web`
5. `submit_answer`: an artist id or "not sure", with the evidence

i wrote the tool loop directly on the anthropic sdk, with no agent framework. the model is claude haiku 5.5.

## what keeps it honest

- the code rejects any artist id that didn't come from a search in the same case. same for links.
- the code rejects a pick backed only by a name and a genre. the agent has to say what ties the artist to the show: a city, a venue, people or a release. (added after the hidden test)
- the code also rejects a pick that isn't the act itself, like one half of a duo or the artist a tribute plays. (added after the first big run)
- with web search on, a second claude checks every pick from a fresh start and tries to prove it wrong. if it can't confirm the pick, the answer becomes "not sure". (added after the first big run)
- the agent never sees my site's own guesses, because those can be the wrong person.
- a crash is counted as an error, never as "not sure".
- every pick is reviewed before it's used. i approved the first batch myself. after that, claude reviews the picks and flags the unclear ones for me. those approvals are never counted as test results.

## one real case

chris foreman at the green mill:

| | answer | cost |
|---|---|---|
| without web search | not sure | $0.001266 |
| with web search | the organist | $0.0137377 |

musicbrainz had an organist with a 2015 album but no city. a web page about a chicago organist who plays the green mill listed the same album, and that tied the two together.

## results

i labeled 10 acts by hand before seeing any of the agent's answers. i used 6 to check it while building and kept 4 hidden for one final run. the scoring is plain code. some of the right answers are "not sure", so the table includes an agent that never picks anyone.

**against my first labels, the agent with web search got 7 of 10. all 3 misses turned out to be my labels, not the agent.** i had marked those acts "not sure", and the agent named the right artist. with the labels fixed it's 10 of 10. i made those fixes after seeing the agent's answers, so read the 10 of 10 as "i checked its picks and they hold up", not as a blind test score.

| | right with my first labels | right with 3 labels fixed | total cost |
|---|---|---|---|
| **6 tuning acts** | | | |
| always "not sure" | 5 of 6 | 4 of 6 | $0 |
| no web search | 5 of 6 | 6 of 6 | $0.0073726 |
| web search | 5 of 6 | 6 of 6 | $0.0942526 |
| **4 hidden acts** | | | |
| always "not sure" | 3 of 4 | 1 of 4 | $0 |
| web search | 2 of 4 | 4 of 4 | $0.0560345 |

every answer that didn't match a label was a pick where i had said "not sure". in the hidden run, one act first got no answer because musicbrainz was too busy. i ran that act again with the same code, and it came out right. its cost is included.

**the 3 labels i fixed:**

- **terry hunter:** i identified the act by its streaming page, and musicbrainz lists that same page on the artist the agent picked.
- **wayne williams:** a chicago house dj. the agent found other listings at the same venue with the same djs.
- **the doomstompers:** a band from queens, new york. the agent had no proof they were the ones on this bill. [st. louis magazine](https://www.stlmag.com/culture/music/mu330-comes-home-for-the-ska-lidays/) does: it names the queens band as an opener for the same headliners the next night.

**what i changed after the hidden test:** on the doomstompers, the agent wrote that nothing tied the band to the show and picked them anyway. it was right, but that was a guess, and a guess can put the wrong artist on my site. now it has to name the tie, and the code refuses a pick without one. every score above is from before that change (commit `f4b6ce2`). i haven't scored the new version, because these 10 acts can't fairly test a fix they inspired. it will probably say "not sure" more often, and that's the trade i want.

**about web search:** it didn't change the score on these 6 acts and cost about 13 times more. i kept it on because its proof is stronger. for terry hunter it found listings with the same lineup at the same venue.

**on real upcoming acts:** i ran the new version on 10 acts my site couldn't match, for $0.168647. it picked an artist for 2 and said "not sure" for 8, and 6 of those 8 came with a web page it thought was the act's own. i approved both picks and all 6 pages. that isn't a score like the ones above, because i decided after reading the agent's proof, and nobody checked whether it missed an artist among the 8. in two cases it found one musicbrainz entry with the right name and still said "not sure", because nothing tied it to the show. that's what the change was for.

**on the first big run:** before the last two changes, the agent worked 196 upcoming acts, including the 10 above. (5 of them ran before the tie rule, and all 5 ended as "not sure".) it picked an artist for 34. in review, 27 picks held up, 5 were wrong and 2 are still open. claude did most of that review, so it isn't a test score either. 4 of the 5 wrong picks weren't the act itself: a band's leader, one half of a duo, a different musician on the same bill, and fall out boy for a night where another band plays their album. the fifth was a party that shares its name with a rapper. the same-act rule and the second look are there for those. **they haven't been measured yet.** `recheck.py` runs them on these same acts.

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
- `second_look.py`: a fresh claude that checks a pick
- `recheck.py`: tries the page lookup and the second look on acts already reviewed
- `score.py`: runs the agent on hand-labeled acts and grades it
- `match.py`: runs the agent on upcoming acts with no match, and picks up where it left off
- `review.py`: shows each pick and asks a person yes or no, then does the same for pages found for acts with no pick
- `test_act_hashes.json`: the labeled acts as hashes, so `match.py` skips them

built with help from claude code.
