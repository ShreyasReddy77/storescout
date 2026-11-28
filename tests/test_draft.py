"""Tests for Drafts at the "judge one Store" seam: saved pages, a fake reader and a fake writer,
so these tests never touch the network or spend quota."""

from pathlib import Path

from storescout.draft import write_draft
from storescout.judge import StoreResult, Verdict, judge_store, load_seller
from tests.fakes import OLIVE_SITE, FakeModel, make_fetcher

SELLER = load_seller(Path(__file__).parent.parent / "sellers" / "ai_support.yaml")

# What the AI reader finds on the olive oil shop: enough for a Contact Verdict.
OLIVE_READ: list[dict[str, object]] = [
    {"action": "open", "url": "https://olive.example/pages/faq"},
    {"action": "finish", "signals": [
        {"kind": "sells", "value": "olive oil", "physical": True,
         "url": "https://olive.example/", "quote": "extra virgin olive oil in squeeze bottles"},
        {"kind": "support_load", "value": "returns only for unopened bottles",
         "url": "https://olive.example/pages/faq",
         "quote": "Returns accepted within 30 days, unopened bottles only."},
    ]},
]

SHORT_LINES = [
    "Your FAQ says returns are only for unopened bottles of olive oil.",
    "Our AI tool answers those returns and order-status questions by chat and email.",
    "Could we show you a two-minute demo next week?",
]


def judge_olive_shop(tmp_path: Path) -> StoreResult:
    result = judge_store("https://olive.example", SELLER, make_fetcher(tmp_path, OLIVE_SITE),
                         FakeModel(OLIVE_READ))
    assert result.verdict == Verdict.CONTACT  # So any rejection below comes from the Draft check.
    return result


def draft_reply(lines: list[str], fact: int = 2, subject: str = "Olive oil returns questions") -> dict[str, object]:
    return {"subject": subject, "lines": lines, "fact": fact}


def test_a_draft_over_90_words_is_rejected_after_one_retry(tmp_path: Path) -> None:
    result = judge_olive_shop(tmp_path)
    long_line = "We would love to tell you all about our olive oil support tool " * 5  # 65 words on its own.
    writer = FakeModel([draft_reply([long_line, *SHORT_LINES[1:]])] * 2)

    outcome = write_draft(result, SELLER, writer)

    assert outcome is not None
    assert outcome.draft is None
    assert len(writer.requests) == 2  # One retry, told what failed.
    assert "words" in writer.requests[1][-1]["content"]
    assert "words" in outcome.failure


def test_a_draft_that_uses_no_checked_signal_is_rejected(tmp_path: Path) -> None:
    result = judge_olive_shop(tmp_path)
    # Fact 2 is "sells: olive oil", but the lines are about candles, which nothing found.
    candles = ["Your scented candles look lovely.", *SHORT_LINES[1:]]
    writer = FakeModel([draft_reply(candles, fact=2, subject="Candle questions"),
                        draft_reply(candles, fact=9, subject="Candle questions")])

    outcome = write_draft(result, SELLER, writer)

    assert outcome is not None
    assert outcome.draft is None
    assert "not on the facts list" in outcome.failure  # Fact 9 does not exist.
    assert "does not mention it" in writer.requests[1][-1]["content"]  # The first try's failure.


def test_a_draft_naming_a_tool_code_did_not_find_is_rejected_then_the_retry_passes(tmp_path: Path) -> None:
    result = judge_olive_shop(tmp_path)
    # One real fact (unopened bottles) plus a made-up one: no Gorgias was found on this Store.
    false_tool = [SHORT_LINES[0], "Loved seeing your Gorgias setup; we can do more.", SHORT_LINES[2]]
    writer = FakeModel([draft_reply(false_tool, fact=3), draft_reply(SHORT_LINES, fact=3)])

    outcome = write_draft(result, SELLER, writer)

    assert "names Gorgias" in writer.requests[1][-1]["content"]
    assert outcome is not None and outcome.draft is not None
    assert outcome.draft.fact == "support_load: returns only for unopened bottles"
    assert outcome.draft.body == (
        "Hi olive.example team,\n\n" + "\n".join(SHORT_LINES) + "\n\nThe AI support tool team"
    )


def test_a_store_that_is_not_contact_gets_no_draft_and_the_model_is_never_called(tmp_path: Path) -> None:
    # The reader finds nothing it can quote, so the read lines are Can't tell: Maybe.
    reader = FakeModel([{"action": "finish", "signals": []}])
    result = judge_store("https://olive.example", SELLER, make_fetcher(tmp_path, OLIVE_SITE), reader)
    writer = FakeModel([])

    assert result.verdict == Verdict.MAYBE
    assert write_draft(result, SELLER, writer) is None
    assert writer.requests == []


def test_a_draft_that_uses_some_but_not_all_of_a_facts_key_words_passes(tmp_path: Path) -> None:
    result = judge_olive_shop(tmp_path)
    # Fact 3's key words are returns, unopened, bottles; this line has two of the three.
    reworded = ["Your FAQ sets clear rules for returns of olive oil bottles.", *SHORT_LINES[1:]]
    writer = FakeModel([draft_reply(reworded, fact=3)] * 2)

    outcome = write_draft(result, SELLER, writer)

    assert outcome is not None and outcome.draft is not None
    assert len(writer.requests) == 1  # Passed on the first try: half the key words is enough.
