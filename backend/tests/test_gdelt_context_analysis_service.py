import pytest

from app.services.gdelt.context_analysis_service import (
    GdeltContextAnalysisService,
)


def make_article(article_id, indicators):
    filler = [f"unique_word_{i}" for i in range(60)]

    content = (
        " ".join(filler)
        + " "
        + " ".join(indicators)
    )

    return {
        "article_id": article_id,
        "title": "Regional operations report",
        "extracted_text": content,
    }


@pytest.mark.parametrize(
    "supply_phrase",
    [
        "distribution network",
        "energy supply",
        "infrastructure damage",
    ],
)
def test_overlapping_supply_phrase_does_not_inflate_score(
    supply_phrase,
):
    service = GdeltContextAnalysisService(None, None)

    article = make_article(
        1,
        [supply_phrase, "mine closure"],
    )

    result = service.analyze_article(article)

    assert result["context_status"] == "INSUFFICIENT_CONTEXT"
    assert result["supply_chain_score"] == 1
    assert result["disruption_score"] >= 1


def test_independent_supply_indicators_can_qualify():
    service = GdeltContextAnalysisService(None, None)

    article = make_article(
        2,
        [
            "distribution network",
            "copper",
            "mine closure",
        ],
    )

    result = service.analyze_article(article)

    assert result["context_status"] == (
        "POTENTIAL_SUPPLY_CHAIN_RELEVANCE"
    )
    assert result["supply_chain_score"] == 2
    assert result["disruption_score"] == 1



def test_exclusion_phrase_rejects_unrelated_article():
    service = GdeltContextAnalysisService(None, None)

    article = make_article(
        3,
        ["drug trafficking"],
    )

    result = service.analyze_article(article)

    assert result["context_status"] == "NOT_SUPPLY_CHAIN_RELEVANT"
    assert "drug trafficking" in result["evidence"]["exclusion_phrases"]


def test_incidental_exclusion_phrase_does_not_override_strong_supply_chain_evidence():
    service = GdeltContextAnalysisService(None, None)

    article = make_article(
        4,
        [
            "drug trafficking",
            "distribution network",
            "copper",
            "mine closure",
        ],
    )

    result = service.analyze_article(article)

    assert result["context_status"] == "POTENTIAL_SUPPLY_CHAIN_RELEVANCE"
    assert result["supply_chain_score"] == 2
    assert result["disruption_score"] == 1
    assert "drug trafficking" in result["evidence"]["exclusion_phrases"]


@pytest.mark.parametrize(
    "exclusion_text",
    [
        "drug\ntrafficking",
        "drug   trafficking",
    ],
)
def test_exclusion_matching_normalizes_whitespace(exclusion_text):
    service = GdeltContextAnalysisService(None, None)

    article = make_article(5, [exclusion_text])
    result = service.analyze_article(article)

    assert "drug trafficking" in result["evidence"]["exclusion_phrases"]
    assert result["context_status"] == "NOT_SUPPLY_CHAIN_RELEVANT"


def test_exclusion_matching_does_not_match_inside_larger_words():
    service = GdeltContextAnalysisService(None, None)

    article = make_article(
        6,
        ["antidrug trafficking"],
    )

    result = service.analyze_article(article)

    assert result["evidence"]["exclusion_phrases"] == []
