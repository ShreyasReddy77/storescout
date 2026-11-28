"""Tests for "judge one Store" with the AI reader. Saved pages come from a fake web server and a
fake model gives scripted replies, so these tests never touch the network or spend quota."""

from pathlib import Path

from storescout.judge import Answer, StoreResult, Verdict, judge_store, load_seller
from tests.fakes import ALLOW_ALL, OLIVE_SITE, PAGES, FakeModel, make_fetcher

SELLER = load_seller(Path(__file__).parent.parent / "sellers" / "ai_support.yaml")


def answer(result: StoreResult, line_id: str) -> Answer:
    return next(a for a in result.answers if a.line_id == line_id)


def test_a_quote_not_on_the_page_is_dropped_and_counted(tmp_path: Path) -> None:
    model = FakeModel([
        {"action": "open", "url": "https://olive.example/pages/faq"},
        {"action": "finish", "signals": [
            {"kind": "sells", "value": "olive oil", "physical": True,
             "url": "https://olive.example/", "quote": "extra virgin olive oil in squeeze bottles"},
            # Spread over two lines on the page: whitespace is normalised before checking.
            {"kind": "support_load", "value": "returns rules",
             "url": "https://olive.example/pages/faq",
             "quote": "Returns accepted within 30 days, unopened bottles only."},
            # Made up: the FAQ never says this.
            {"kind": "support_load", "value": "lifetime returns",
             "url": "https://olive.example/pages/faq", "quote": "Free returns for life"},
        ]},
    ])

    result = judge_store("https://olive.example", SELLER, make_fetcher(tmp_path, OLIVE_SITE), model)

    assert result.made_up == 1
    assert [s.quote for s in result.dropped] == ["Free returns for life"]
    assert answer(result, "sells_physical_goods").value == "Yes"
    support = answer(result, "heavy_support_load")
    assert support.value == "Yes"
    assert [e.snippet for e in support.evidence] == [
        "Returns accepted within 30 days, unopened bottles only."
    ]
    assert result.verdict == Verdict.CONTACT
    # The model was shown the FAQ page it asked for.
    assert "Returns accepted within 30 days" in model.requests[1][-1]["content"]
    # Every step is logged: the page asked for, then the finish with what was kept and dropped.
    assert [(s.action, s.url) for s in result.steps] == [
        ("open", "https://olive.example/pages/faq"),
        ("finish", None),
    ]
    assert "dropped 1" in result.steps[1].outcome


def test_when_the_reader_finds_nothing_the_read_lines_are_cant_tell_so_maybe(tmp_path: Path) -> None:
    # A price is found, but nothing about what it sells or its support load.
    model = FakeModel([
        {"action": "finish", "signals": [
            {"kind": "price_range", "value": "$12 - $38", "physical": None,
             "url": "https://olive.example/", "quote": "from $12 to $38"},
        ]},
    ])

    result = judge_store("https://olive.example", SELLER, make_fetcher(tmp_path, OLIVE_SITE), model)

    assert answer(result, "sells_physical_goods").value == "Can't tell"
    assert answer(result, "heavy_support_load").value == "Can't tell"
    assert result.verdict == Verdict.MAYBE  # Missing is not the same as No, so never Skip.
    assert result.reason == (
        "Maybe: sells physical goods (Can't tell), heavy support load (Can't tell)."
    )


def test_a_non_shop_is_skip_with_reason_not_a_shop(tmp_path: Path) -> None:
    site = {"/robots.txt": ALLOW_ALL, "/": (PAGES / "software_company.html").read_text(encoding="utf-8")}
    model = FakeModel([
        {"action": "finish", "signals": [
            {"kind": "sells", "value": "AI software for customer teams", "physical": False,
             "url": "https://ailabs.example/", "quote": "The AI platform for customer teams"},
        ]},
    ])

    result = judge_store("https://ailabs.example", SELLER, make_fetcher(tmp_path, site), model)

    sells = answer(result, "sells_physical_goods")
    assert sells.value == "No"
    assert sells.evidence[0].snippet == "The AI platform for customer teams"
    assert result.verdict == Verdict.SKIP
    assert "Not a shop: sells AI software for customer teams." in result.reason
