"""web search, with a scripted claude. nothing here touches the internet."""

from types import SimpleNamespace as NS

import pytest
from test_agent import ANSWER, SEARCH, SHOW, FakeMusicBrainz, tools

from agent import MODEL, SYSTEM, TOOLS, Detective, setup
from case import Case
from investigate import cost, investigate

PAGE = "https://test-person.example"


def web_answer(link):
    answer = {"artist_id": "not sure", "evidence": "own page", "tie": "none", "link": link}
    return "submit_answer", answer


def searched(content, stop_reason="pause_turn"):
    """what the api sends back after it ran one web search."""
    usage = NS(
        input_tokens=100, output_tokens=10, server_tool_use=NS(web_search_requests=1)
    )
    query = NS(type="server_tool_use", name="web_search", input={"query": "test person chicago"})
    result = NS(type="web_search_tool_result", content=content)
    return NS(stop_reason=stop_reason, usage=usage, content=[query, result])


def client_with(*responses):
    script = iter(responses)
    calls = []

    def create(**request):
        calls.append({**request, "messages": list(request["messages"])})
        return next(script)

    return NS(messages=NS(create=create), calls=calls)


def detective_with(*responses):
    return Detective(Case(SHOW, FakeMusicBrainz()), client=client_with(*responses), web=True)


def test_off_is_exactly_the_old_agent():
    assert setup(web=False) == (SYSTEM, TOOLS)
    assert "web_search" not in [t["name"] for t in TOOLS]


def test_on_blocks_spotify_and_our_own_site():
    search = next(t for t in setup(web=True)[1] if t["name"] == "web_search")
    assert search["blocked_domains"] == ["spotify.com", "whatsthewoo.com"]
    assert search["max_uses"] == 3


def test_a_link_from_a_search_is_accepted():
    detective = detective_with(searched([NS(url=PAGE)]), tools(web_answer(PAGE)))
    assert detective.solve()["link"] == PAGE
    assert detective.web_searches == 1
    assert detective.tool_log[0]["input"] == {"query": "test person chicago"}


def test_a_made_up_link_is_rejected():
    detective = detective_with(
        searched([NS(url=PAGE)]),
        tools(web_answer("https://made-up.example")),
        tools(web_answer("none")),
    )
    assert detective.solve()["link"] == "none"
    assert [step["failed"] for step in detective.tool_log] == [False, True, False]


def test_a_web_page_does_not_unlock_an_artist_id():
    made_up = ("submit_answer", {"artist_id": PAGE, "evidence": "x", "tie": "venue", "link": PAGE})
    detective = detective_with(
        searched([NS(url=PAGE)]), tools(made_up), tools(web_answer(PAGE))
    )
    assert detective.solve()["artist_id"] == "not sure"


def test_a_paused_search_is_sent_back_unchanged():
    paused = searched([NS(url=PAGE)])
    detective = detective_with(paused, tools(web_answer(PAGE)))
    detective.solve()
    last_message = detective.client.calls[1]["messages"][-1]
    assert last_message == {"role": "assistant", "content": paused.content}


def test_a_failed_search_is_logged_and_does_not_crash():
    failed = searched(NS(error_code="unavailable"))
    detective = detective_with(failed, tools(web_answer("none")))
    assert detective.solve()["artist_id"] == "not sure"
    assert detective.tool_log[1] == {
        "tool": "web_search", "input": {"error": "unavailable"}, "failed": True,
    }  # fmt: skip


def test_search_fees_are_in_the_cost():
    assert cost(MODEL, 0, 0, web_searches=3) == pytest.approx(0.03)
    book = NS(get_show=lambda show_id, act_id: SHOW)
    client = client_with(searched([]), tools(SEARCH), tools(ANSWER))
    result = investigate("s", "a", book, FakeMusicBrainz(), client, web=True)
    assert result["web_searches"] == 1
    assert result["cost"] == pytest.approx(cost(MODEL, 300, 30, 1))

