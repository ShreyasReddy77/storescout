"""Tests for the Answer key: the judge at the "judge one Store" seam (saved pages, a fake judge
model), the headless browser's script list turned into tools, and the spot-check score.
No network, no quota, no browser."""

from pathlib import Path

from storescout.answer_key import agreement_rate, judge_for_key, tools_from_scripts
from storescout.judge import Verdict, load_seller
from tests.fakes import OLIVE_SITE, FakeModel, make_fetcher

SELLER = load_seller(Path(__file__).parent.parent / "sellers" / "ai_support.yaml")
OLIVE_SCRIPTS = [
    "https://cdn.shopify.com/s/trekkie.storefront.min.js",
    "https://cdn.judge.me/widget_preloader.js",
]


def test_the_judge_reads_the_faq_and_a_made_up_quote_cannot_decide_the_verdict(tmp_path: Path) -> None:
    judge = FakeModel([{"answers": [
        {"line_id": "sells_physical_goods", "value": "Yes", "url": "https://olive.example/",
         "quote": "extra virgin olive oil in squeeze bottles", "why": "Sells olive oil that ships."},
        # Made up: the FAQ never says this.
        {"line_id": "heavy_support_load", "value": "Yes", "url": "https://olive.example/pages/faq",
         "quote": "Free returns for life", "why": "Generous returns."},
    ]}])

    result = judge_for_key("https://olive.example", SELLER, make_fetcher(tmp_path, OLIVE_SITE),
                           judge, tools_from_scripts(OLIVE_SCRIPTS))

    shown = judge.requests[0][-1]["content"]
    assert "Returns accepted within 30 days" in shown  # Code picked the FAQ page from its link name.
    answers = {a.line_id: a for a in result.answers}
    assert answers["sells_physical_goods"].quote_found is True
    assert answers["heavy_support_load"].quote_found is False
    assert result.made_up == 1
    # Tool lines come from the browser's scripts, by code: Shopify yes, no support tool, Judge.me.
    assert [answers[line].value for line in ("on_shopify", "no_support_tool", "has_reviews_app")] == [
        "Yes", "Yes", "Yes"]
    # Support load rests only on the Made-up quote, so it counts as Can't tell: Maybe, not Contact.
    assert result.verdict == Verdict.MAYBE


def test_a_line_the_judge_leaves_out_is_cant_tell(tmp_path: Path) -> None:
    judge = FakeModel([{"answers": [
        {"line_id": "sells_physical_goods", "value": "Yes", "url": "https://olive.example/",
         "quote": "extra virgin olive oil in squeeze bottles", "why": "Sells olive oil."},
    ]}])

    result = judge_for_key("https://olive.example", SELLER, make_fetcher(tmp_path, OLIVE_SITE),
                           judge, tools_from_scripts(OLIVE_SCRIPTS))

    support = next(a for a in result.answers if a.line_id == "heavy_support_load")
    assert support.value == "Can't tell"
    assert result.verdict == Verdict.MAYBE


def test_scripts_the_browser_recorded_give_the_tools_found() -> None:
    scripts = [
        "https://cdn.shopify.com/s/files/1/0001/t/2/assets/theme.js",
        "https://config.gorgias.chat/bundle-loader/01ABC",  # Added after the page opened.
        "https://cdn-static.okendo.io/referrals/js/referrals-api.js",  # Referrals, not reviews.
        "https://www.googletagmanager.com/gtm.js",
    ]

    tools = tools_from_scripts(scripts)

    assert [(t.tool, t.category) for t in tools] == [("Shopify", "platform"), ("Gorgias", "support")]
    assert tools[1].evidence.snippet == "https://config.gorgias.chat/bundle-loader/01ABC"


def test_seven_agrees_out_of_ten_spot_checks_is_70_percent() -> None:
    assert agreement_rate([True] * 7 + [False] * 3) == 0.7
    assert agreement_rate([]) is None  # Nothing marked yet: no rate, not 0%.
