
from app.services.gdelt.content_quality_service import (
    GdeltContentQualityService,
)


def test_empty_content_is_low_quality():
    service = GdeltContentQualityService()

    result = service.assess("Example article", "")

    assert result["quality_status"] == "LOW_QUALITY_CONTENT"


def test_short_content_is_low_quality():
    service = GdeltContentQualityService()

    result = service.assess(
        "Example article",
        "This is a very short article with insufficient information.",
    )

    assert result["quality_status"] == "LOW_QUALITY_CONTENT"


def test_unrelated_title_and_content_requires_review():
    service = GdeltContentQualityService()

    title = (
        "PHOTOS CFC Parade Across Walnut Street Bridge "
        "Honors National Champs"
    )

    text = """
    The Tennessee Department of Transportation announced its latest
    strike force activities across the state. Officials discussed road
    maintenance, public safety, traffic enforcement and upcoming
    transportation projects. The department also published updates
    about regional activities and public services. Local authorities
    provided information about several unrelated community events.
    Officials shared additional details about ongoing administrative
    activities and upcoming public announcements. The report included
    updates from several departments and regional organizations.

    The transportation department also discussed routine maintenance
    schedules, public information campaigns and regional coordination.
    Officials provided additional information about department programs,
    local administrative matters and community activities. The published
    report contained general updates from public agencies and did not
    provide details about the parade mentioned in the article headline.
    """

    result = service.assess(title, text)

    assert result["quality_status"] == "REVIEW_REQUIRED"
    assert "TITLE_CONTENT_MISMATCH" in result["quality_flags"]


def test_quality_service_does_not_classify_supply_chain_relevance():
    service = GdeltContentQualityService()

    text = """
    A manufacturing company announced an expansion of its production
    facility. The investment will increase manufacturing capacity and
    support regional industrial production. The company works with
    several suppliers to procure raw materials and components. Its
    logistics partners transport products to distribution centres.

    The project is expected to improve operational efficiency and
    increase production capacity over the coming years. Management
    discussed procurement planning, inventory management and
    transportation requirements for the expanded facility. The company
    also plans to improve its production processes, workforce capacity
    and relationships with regional manufacturing partners.

    The expansion is part of a long-term business strategy. Company
    representatives explained that additional equipment will be
    installed and that production activities will continue during
    the implementation period. The announcement did not report any
    current disruption to its manufacturing or distribution operations.
    """

    result = service.assess(
        "Manufacturing company expands production facility",
        text,
    )

    assert result["quality_status"] in (
        "ACCEPTABLE",
        "REVIEW_REQUIRED",
    )
    assert "context_status" not in result
    assert "supply_chain_score" not in result


def test_result_contains_rule_version():
    service = GdeltContentQualityService()

    result = service.assess("Example", "Some article text.")

    assert result["rule_version"] == "GDELT-CONTENT-QUALITY-1.2"
