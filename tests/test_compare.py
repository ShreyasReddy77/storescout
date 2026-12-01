"""Tests for the "score the comparison" seam: saved Approach results and the Answer key in, the
comparison table out. Every expected number is worked out by hand from the 3-Store fixture below."""

from pathlib import Path

import pytest

from storescout.compare import Approach, ApproachStore, Claim, KeyStore, ai_only_judge, score, without_check
from storescout.judge import AnswerValue, Verdict, judge_store, load_seller
from tests.fakes import OLIVE_SITE, FakeModel, make_fetcher

SELLER = load_seller(Path(__file__).parent.parent / "sellers" / "ai_support.yaml")

TOOL_LINES = ["on_shopify", "no_support_tool", "has_reviews_app"]
FOUND, MADE_UP_KEPT, MADE_UP_DROPPED = (Claim(found=True, used=True), Claim(found=False, used=True),
                                         Claim(found=False, used=False))


def tools(shopify: AnswerValue, no_support: AnswerValue, reviews: AnswerValue) -> dict[str, AnswerValue]:
    return {"on_shopify": shopify, "no_support_tool": no_support, "has_reviews_app": reviews}


KEY = [
    KeyStore(url="https://a.example/", category="home", verdict=Verdict.CONTACT,
             answers=tools("Yes", "Yes", "No")),
    KeyStore(url="https://b.example/", category="beauty", verdict=Verdict.SKIP,
             answers=tools("Yes", "No", "Yes")),
    KeyStore(url="https://c.example/", category="non-shop", verdict=Verdict.SKIP,
             answers=tools("No", "Yes", "No")),
]


def result(approach: Approach, url: str, verdict: Verdict | None, answers: dict[str, AnswerValue],
           claims: list[Claim], calls: int, tokens: tuple[int, int], cost: float,
           seconds: float | None) -> ApproachStore:
    return ApproachStore(approach=approach, model="small", url=url, verdict=verdict, answers=answers,
                         claims=claims, calls=calls, input_tokens=tokens[0], output_tokens=tokens[1],
                         cost_usd=cost, seconds=seconds)


RESULTS = [
    # StoreScout full: right on a (one wrong tool line), wrong on b, c not judged (model failed).
    result("full", "https://a.example/", Verdict.CONTACT, tools("Yes", "Yes", "Yes"),
           [FOUND, FOUND, MADE_UP_DROPPED], 2, (1000, 100), 0.003, 4.0),
    result("full", "https://b.example/", Verdict.MAYBE, tools("Yes", "No", "Yes"),
           [FOUND], 3, (2000, 200), 0.006, 8.0),
    result("full", "https://c.example/", None, {}, [], 0, (0, 0), 0.0, None),
    # AI does everything: only a and b saved so far (run stopped). Right on b, wrong on a.
    result("ai-only", "https://a.example/", Verdict.SKIP, tools("Yes", "No", "No"),
           [MADE_UP_KEPT, FOUND], 1, (3000, 300), 0.0, 5.0),
    result("ai-only", "https://b.example/", Verdict.SKIP, tools("Yes", "No", "Yes"),
           [MADE_UP_KEPT], 1, (2000, 100), 0.0, 3.0),
]


def test_a_hand_built_fixture_gives_the_exact_table() -> None:
    rows = {row.approach: row for row in score(RESULTS, KEY, TOOL_LINES)}

    full = rows["full"]
    assert (full.stores, full.done, full.judged, full.correct) == (3, 3, 2, 1)
    assert (full.claims, full.made_up, full.made_up_kept) == (4, 1, 0)
    assert (full.wrong_tool_lines, full.tool_lines) == (1, 6)  # Judged Stores only: 2 x 3 lines.
    assert (full.non_shops_skip, full.non_shops) == (0, 1)  # c was not judged, so not a Skip.
    assert full.calls_per_store == pytest.approx(5 / 3)
    assert full.tokens_per_store == pytest.approx(3300 / 3)
    assert full.cost_per_store == pytest.approx(0.003)
    assert full.seconds_per_store == pytest.approx(6.0)  # c has no time, so it is left out.

    ai = rows["ai-only"]
    # c was never saved: still one of the 3 Stores, counted as not judged and not correct.
    assert (ai.stores, ai.done, ai.judged, ai.correct) == (3, 2, 2, 1)
    assert (ai.claims, ai.made_up, ai.made_up_kept) == (3, 2, 2)
    assert (ai.wrong_tool_lines, ai.tool_lines) == (1, 6)
    assert (ai.non_shops_skip, ai.non_shops) == (0, 1)
    assert ai.tokens_per_store == pytest.approx(5400 / 2)  # Per Store saved, not per key Store.
    assert ai.seconds_per_store == pytest.approx(4.0)


def test_rows_come_in_table_order_whatever_order_the_results_are_saved_in() -> None:
    rows = score(list(reversed(RESULTS)), KEY, TOOL_LINES)

    assert [row.approach for row in rows] == ["ai-only", "full"]


def test_same_stores_counts_only_stores_every_approach_on_the_model_judged() -> None:
    # AI does everything also judges c (right): 2 of 3 overall, but c drops out of the same-Stores
    # count because full failed there, so both are marked on a and b only.
    ai_on_c = result("ai-only", "https://c.example/", Verdict.SKIP, tools("No", "Yes", "No"),
                     [], 1, (1000, 100), 0.0, 2.0)
    rows = {row.approach: row for row in score(RESULTS + [ai_on_c], KEY, TOOL_LINES)}

    assert (rows["ai-only"].correct, rows["ai-only"].stores) == (2, 3)
    assert (rows["ai-only"].same_stores_correct, rows["ai-only"].same_stores) == (1, 2)
    assert (rows["full"].same_stores_correct, rows["full"].same_stores) == (1, 2)


# "AI does everything" at the "judge one Store" seam: saved pages, a fake model.
TREKKIE = "https://cdn.shopify.com/s/trekkie.storefront.min.js"
OLIVE_WITH_SCRIPT = {**OLIVE_SITE, "/": OLIVE_SITE["/"].replace("</head>", f'<script src="{TREKKIE}"></script></head>')}


def ai_line(line_id: str, value: str, url: str = "", quote: str = "") -> dict[str, str]:
    return {"line_id": line_id, "value": value, "url": url, "quote": quote, "why": "..."}


def test_ai_only_gives_its_own_verdict_and_its_made_up_claims_are_counted_but_kept(tmp_path: Path) -> None:
    model = FakeModel([{
        "answers": [
            ai_line("on_shopify", "Yes", TREKKIE, TREKKIE),  # A script address it was shown.
            ai_line("no_support_tool", "Yes"),  # Nothing there to quote: not a claim.
            ai_line("sells_physical_goods", "Yes", "https://olive.example/",
                    "extra virgin olive oil in squeeze bottles"),
            ai_line("heavy_support_load", "Yes", "https://olive.example/pages/faq",
                    "Free returns for life"),  # Made up: the FAQ never says this.
            ai_line("has_reviews_app", "No"),
        ],
        "verdict": "Contact",
        "reason": "Shopify store selling olive oil with generous returns.",
    }])

    result = ai_only_judge("https://olive.example", SELLER, make_fetcher(tmp_path, OLIVE_WITH_SCRIPT), model)

    shown = model.requests[0][-1]["content"]
    assert TREKKIE in shown and "Returns accepted within 30 days" in shown  # Scripts and the FAQ.
    assert len(model.requests) == 1
    assert result.verdict == Verdict.CONTACT  # Its own Verdict, though it rests on a Made-up claim.
    assert result.answers["heavy_support_load"] == "Yes"
    assert [(c.about, c.found, c.used) for c in result.claims] == [
        ("on_shopify", True, True),
        ("sells_physical_goods", True, True),
        ("heavy_support_load", False, True),
    ]


def test_ai_only_saying_a_tool_is_there_without_a_quote_is_a_made_up_claim(tmp_path: Path) -> None:
    model = FakeModel([{
        "answers": [ai_line("on_shopify", "Yes"), ai_line("no_support_tool", "No")],
        "verdict": "Skip",
        "reason": "Has a helpdesk.",
    }])

    result = ai_only_judge("https://olive.example", SELLER, make_fetcher(tmp_path, OLIVE_WITH_SCRIPT), model)

    assert [(c.about, c.found) for c in result.claims] == [("on_shopify", False), ("no_support_tool", False)]
    assert result.answers["sells_physical_goods"] == "Can't tell"  # Left out: Can't tell.


def test_ai_only_with_a_reply_that_is_not_json_is_not_judged(tmp_path: Path) -> None:
    model = FakeModel([])
    model.replies = ["I think this store is great!"]

    result = ai_only_judge("https://olive.example", SELLER, make_fetcher(tmp_path, OLIVE_WITH_SCRIPT), model)

    assert result.verdict is None
    assert result.error is not None


def test_without_the_check_a_made_up_support_load_quote_turns_maybe_into_contact(tmp_path: Path) -> None:
    model = FakeModel([{"action": "finish", "signals": [
        {"kind": "sells", "value": "olive oil", "physical": True,
         "url": "https://olive.example/", "quote": "extra virgin olive oil in squeeze bottles"},
        {"kind": "support_load", "value": "lifetime returns",
         "url": "https://olive.example/pages/faq", "quote": "Free returns for life"},  # Made up.
    ]}])
    full = judge_store("https://olive.example", SELLER, make_fetcher(tmp_path, OLIVE_SITE), model)

    no_check = without_check(full, SELLER)

    assert full.verdict == Verdict.MAYBE  # The Made-up quote was dropped: support load Can't tell.
    assert no_check.verdict == Verdict.CONTACT
    assert no_check.answers["heavy_support_load"] == "Yes"
    assert no_check.answers["on_shopify"] == "Yes"  # Tool lines are untouched.
