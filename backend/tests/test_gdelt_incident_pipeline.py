
from app.services.gdelt.incident_pipeline_service import (
    GdeltIncidentPipelineService,
)

from app.services.gdelt.supply_chain_impact_models import (
    ASSESSMENT_COMPLETED,
    EVENT_ONLY,
    POTENTIAL_SUPPLY_CHAIN_IMPACT,
    CONFIRMED_SUPPLY_CHAIN_IMPACT,
    SupplyChainImpactAssessment,
)


class FakeContentRepository:

    def __init__(self, content):
        self.content = content

    def get_content(self, article_id):
        return self.content


class FakeQualityRuleService:
    RULE_VERSION = "TEST-QUALITY-1.0"


class FakeExtractionService:

    RULE_VERSION = "TEST-EXTRACTION-1.0"

    def __init__(self, incidents):
        self.incidents = incidents

    def extract(self, title, article_text):
        return {
            "status": "COMPLETED",
            "incidents": self.incidents,
        }


class FakeImpactAssessmentService:

    def __init__(self, assessment):
        self.assessment = assessment
        self.assessed_incidents = []

    def assess_incident(
        self,
        article_text,
        incident,
        content_quality_status,
    ):
        self.assessed_incidents.append(incident)
        return self.assessment


class FakeMultipleImpactAssessmentService:

    def __init__(self, assessments):
        self.assessments = assessments
        self.assessed_incidents = []

    def assess_incident(
        self,
        article_text,
        incident,
        content_quality_status,
    ):
        self.assessed_incidents.append(incident)

        return self.assessments[len(self.assessed_incidents) - 1]


class FakeQualityAssessmentService:

    def __init__(self):
        self.quality_service = FakeQualityRuleService()

    def assess_article(self, article_id, title, extracted_text):
        quality_status = (
            "LOW_QUALITY"
            if len((extracted_text or "").strip()) < 100
            else "ACCEPTABLE"
        )

        return {
            "article_id": article_id,
            "quality_status": quality_status,
            "quality_version": self.quality_service.RULE_VERSION,
        }


class FakeIncidentRepository:

    def __init__(self):
        self.incidents = []
        self.runs = {}

    def get_extraction_run(
        self,
        article_id,
        content_hash,
        pipeline_version,
        quality_version,
        extraction_version,
    ):
        key = (
            article_id,
            content_hash,
            pipeline_version,
            quality_version,
            extraction_version,
        )
        return self.runs.get(key)

    def save_extraction_run(
        self,
        article_id,
        content_hash,
        pipeline_version,
        quality_version,
        extraction_version,
        quality_status,
        result,
        incidents,
        article_text,
    ):
        key = (
            article_id,
            content_hash,
            pipeline_version,
            quality_version,
            extraction_version,
        )

        existing = self.runs.get(key)

        if existing is not None:
            return existing

        saved = []

        for incident in incidents:
            incident_id = f"fake-{len(self.incidents) + 1}"
            self.incidents.append(incident)

            saved.append({
                "incident_id": incident_id,
                "incident_type": incident["incident_type"],
                "title": incident["title"],
                "evidence": incident.get("evidence", []),
            })

        completed = {
            **result,
            "run_id": f"run-{len(self.runs) + 1}",
            "article_id": article_id,
            "content_hash": content_hash,
            "pipeline_version": pipeline_version,
            "quality_version": quality_version,
            "extraction_version": extraction_version,
            "quality_status": quality_status,
            "incident_count": len(saved),
            "incidents": saved,
            "reused": False,
        }

        self.runs[key] = completed
        return completed


def create_pipeline(
    content,
    incident_repository,
    extraction_service=None,
    impact_assessment_service=None,
):
    return GdeltIncidentPipelineService(
        content_repository=FakeContentRepository(content),
        incident_repository=incident_repository,
        quality_assessment_service=FakeQualityAssessmentService(),
        extraction_service=extraction_service,
        impact_assessment_service=impact_assessment_service,
    )


def test_process_article_saves_incident():

    content = {
        "title": "Port operations suspended after severe weather",
        "extracted_text": """
        Authorities reported that port operations were suspended
        after severe weather affected the harbour. The incident
        disrupted cargo movement across the region and affected
        several commercial shipping activities.

        Port authorities confirmed that vessel movements were
        temporarily restricted while safety inspections were
        conducted. Shipping companies were advised to monitor
        official operational updates before scheduling additional
        cargo movements.

        Local officials are assessing the condition of port
        infrastructure and reviewing the impact on cargo handling.
        Maritime operators are coordinating with terminal
        representatives to understand the operational situation.

        The suspension has created uncertainty for businesses
        dependent on maritime transportation. Logistics companies
        are reviewing shipment schedules and communicating with
        customers about possible changes to delivery arrangements.

        Further information about the duration of the suspension
        and the number of affected shipments has not yet been
        confirmed. Authorities stated that additional updates
        would be published after the safety assessment is complete.

        The report describes a current operational interruption
        involving port activities. It does not identify specific
        suppliers, affected commodities or individual customer
        orders. Those relationships require additional evidence.

        Port operations remain subject to ongoing assessment by the
        responsible authorities. Terminal operators are checking equipment,
        reviewing vessel schedules and coordinating with shipping companies.
        Some cargo handling activities may resume once the inspection process
        is completed. Businesses using the port have been advised to verify
        shipment status directly with their logistics providers. The report
        does not establish which individual shipments are delayed or quantify
        the financial impact. Any assessment of supplier exposure or customer
        delivery risk must therefore be performed using separate operational
        records and verified supplier information.
        """,
    }

    incident_repository = FakeIncidentRepository()
    service = create_pipeline(content, incident_repository)

    result = service.process_article(1)

    assert result["status"] == "INCIDENTS_SAVED"
    assert result["incident_count"] >= 1
    assert len(incident_repository.incidents) >= 1


def test_missing_content_is_not_processed():

    incident_repository = FakeIncidentRepository()
    service = create_pipeline(None, incident_repository)

    result = service.process_article(999)

    assert result["status"] == "CONTENT_NOT_FOUND"
    assert result["incident_count"] == 0
    assert len(incident_repository.incidents) == 0


def test_low_quality_content_is_not_processed():

    incident_repository = FakeIncidentRepository()

    content = {
        "title": "Port closure",
        "extracted_text": "Port closed.",
    }

    service = create_pipeline(content, incident_repository)

    result = service.process_article(1)

    assert result["status"] == "QUALITY_REVIEW_REQUIRED"
    assert result["incident_count"] == 0
    assert len(incident_repository.incidents) == 0


def test_unrelated_article_does_not_create_incident():

    content = {
        "title": "Education policy announcement for schools",
        "extracted_text": """
        The government announced a new education policy
        for schools across the country. The announcement
        describes changes to school administration and
        educational programmes.

        Officials explained the implementation timeline
        and policy objectives. Education department
        representatives discussed improvements to teaching
        resources, curriculum planning and school administration.

        The policy announcement includes recommendations
        for educational institutions and local authorities.
        Schools will receive additional guidance about
        administrative procedures and programme implementation.

        Officials also discussed teacher training, classroom
        management and the development of educational resources.
        The department will coordinate with regional education
        offices to communicate the proposed changes.

        Further details will be published by the department
        after consultation with relevant educational authorities.
        The announcement focuses on education policy and school
        administration rather than industrial or transportation
        operations.

        No factory closure, port disruption, transportation
        interruption, trade restriction or commodity shortage
        is reported in this announcement.

        The department also plans to arrange meetings with school principals
        and education administrators. These meetings will explain the policy
        changes and provide guidance on the administrative responsibilities
        of participating institutions. Teachers and school management teams
        will be invited to share feedback during the consultation period.
        The announcement does not discuss manufacturing facilities, ports,
        shipping routes, logistics providers, industrial production,
        international trade or the availability of raw materials. Its subject
        remains limited to education policy and school administration.
        """,
    }

    incident_repository = FakeIncidentRepository()
    service = create_pipeline(content, incident_repository)

    result = service.process_article(1)

    assert result["status"] == "NO_INCIDENTS_FOUND"
    assert result["incident_count"] == 0
    assert len(incident_repository.incidents) == 0


def test_potential_impact_is_assessed_but_not_persisted():

    content = {
        "title": "Port workers announce possible strike",
        "extracted_text": (
            "Port workers announced a possible strike next week. "
            "The announcement has raised concerns among shipping "
            "companies and logistics operators. Authorities are "
            "monitoring the situation and discussing possible "
            "operational arrangements with port representatives."
        ),
    }

    incident = {
        "incident_type": "PORT_DISRUPTION",
        "title": "Potential port disruption",
        "evidence": [],
    }

    assessment = SupplyChainImpactAssessment(
        assessment_status=ASSESSMENT_COMPLETED,
        overall_outcome=POTENTIAL_SUPPLY_CHAIN_IMPACT,
        qualifies_as_incident=False,
        reason_codes=["CREDIBLE_OPERATIONAL_THREAT"],
        confidence="MEDIUM",
        review_required=True,
    )

    incident_repository = FakeIncidentRepository()

    extraction_service = FakeExtractionService([
        incident,
    ])

    impact_service = FakeImpactAssessmentService(
        assessment,
    )

    service = create_pipeline(
        content,
        incident_repository,
        extraction_service=extraction_service,
        impact_assessment_service=impact_service,
    )

    result = service.process_article(10)

    # Extraction and assessment must both happen.
    assert result["extracted_incident_count"] == 1
    assert result["impact_assessment_count"] == 1
    assert len(impact_service.assessed_incidents) == 1

    # Potential impact must not become a confirmed incident.
    assert result["status"] == "NO_CONFIRMED_SUPPLY_CHAIN_IMPACT"
    assert result["incident_count"] == 0
    assert len(incident_repository.incidents) == 0

    # Assessment history must still be retained.
    assert len(result["impact_assessments"]) == 1

    saved_assessment = result["impact_assessments"][0]["assessment"]

    assert (
        saved_assessment["overall_outcome"]
        == POTENTIAL_SUPPLY_CHAIN_IMPACT
    )
    assert saved_assessment["qualifies_as_incident"] is False


def test_event_only_assessment_is_retained_but_not_persisted():
    content = {
        "title": "Regional authorities hold supply chain meeting",
        "extracted_text": (
            "Regional authorities held a meeting with logistics companies "
            "to discuss supply chain preparedness. Representatives reviewed "
            "existing coordination procedures and discussed general "
            "contingency planning. No production, transportation, port, "
            "or trade operations were reported as disrupted."
        ),
    }

    incident = {
        "incident_type": "OTHER",
        "title": "Regional supply chain preparedness meeting",
        "evidence": [],
    }

    assessment = SupplyChainImpactAssessment(
        assessment_status=ASSESSMENT_COMPLETED,
        overall_outcome=EVENT_ONLY,
        qualifies_as_incident=False,
        reason_codes=["NO_OPERATIONAL_IMPACT_EVIDENCE"],
        confidence="LOW",
        review_required=False,
    )

    incident_repository = FakeIncidentRepository()
    extraction_service = FakeExtractionService([incident])
    impact_service = FakeImpactAssessmentService(assessment)

    service = create_pipeline(
        content,
        incident_repository,
        extraction_service=extraction_service,
        impact_assessment_service=impact_service,
    )

    result = service.process_article(11)

    assert result["extracted_incident_count"] == 1
    assert result["impact_assessment_count"] == 1
    assert result["status"] == "NO_CONFIRMED_SUPPLY_CHAIN_IMPACT"
    assert result["incident_count"] == 0
    assert len(incident_repository.incidents) == 0

    saved_assessment = result["impact_assessments"][0]["assessment"]
    assert saved_assessment["overall_outcome"] == EVENT_ONLY
    assert saved_assessment["qualifies_as_incident"] is False


def test_multiple_incidents_are_assessed_independently():

    content = {
        "title": "Multiple supply chain events reported",
        "extracted_text": (
            "Port operations were suspended following severe weather. "
            "Transport workers may announce a strike next week. "
            "Regional authorities also held a general preparedness meeting "
            "with logistics companies to discuss contingency planning."
        ),
    }

    incidents = [
        {
            "incident_type": "PORT_DISRUPTION",
            "title": "Confirmed port disruption",
            "evidence": [],
        },
        {
            "incident_type": "TRANSPORT_DISRUPTION",
            "title": "Potential transport disruption",
            "evidence": [],
        },
        {
            "incident_type": "OTHER",
            "title": "General preparedness meeting",
            "evidence": [],
        },
    ]

    assessments = [
        SupplyChainImpactAssessment(
            assessment_status=ASSESSMENT_COMPLETED,
            overall_outcome=CONFIRMED_SUPPLY_CHAIN_IMPACT,
            qualifies_as_incident=True,
            reason_codes=["CONFIRMED_OPERATIONAL_IMPACT"],
            confidence="HIGH",
        ),
        SupplyChainImpactAssessment(
            assessment_status=ASSESSMENT_COMPLETED,
            overall_outcome=POTENTIAL_SUPPLY_CHAIN_IMPACT,
            qualifies_as_incident=False,
            reason_codes=["CREDIBLE_OPERATIONAL_THREAT"],
            confidence="MEDIUM",
            review_required=True,
        ),
        SupplyChainImpactAssessment(
            assessment_status=ASSESSMENT_COMPLETED,
            overall_outcome=EVENT_ONLY,
            qualifies_as_incident=False,
            reason_codes=["NO_OPERATIONAL_IMPACT_EVIDENCE"],
            confidence="LOW",
        ),
    ]

    incident_repository = FakeIncidentRepository()
    extraction_service = FakeExtractionService(incidents)

    impact_service = FakeMultipleImpactAssessmentService(assessments)

    service = create_pipeline(
        content,
        incident_repository,
        extraction_service=extraction_service,
        impact_assessment_service=impact_service,
    )

    result = service.process_article(12)

    assert result["extracted_incident_count"] == 3
    assert result["impact_assessment_count"] == 3
    assert len(impact_service.assessed_incidents) == 3

    assert result["status"] == "INCIDENTS_SAVED"
    assert result["incident_count"] == 1
    assert len(incident_repository.incidents) == 1

    assert incident_repository.incidents[0]["title"] == (
        "Confirmed port disruption"
    )

    outcomes = [
        item["assessment"]["overall_outcome"]
        for item in result["impact_assessments"]
    ]

    assert outcomes == [
        CONFIRMED_SUPPLY_CHAIN_IMPACT,
        POTENTIAL_SUPPLY_CHAIN_IMPACT,
        EVENT_ONLY,
    ]

    assert [
        item["assessment"]["qualifies_as_incident"]
        for item in result["impact_assessments"]
    ] == [True, False, False]


def test_reprocessing_same_article_reuses_cached_incident_run():
    content = {
        "title": "Port operations suspended after severe weather",
        "extracted_text": """
        Authorities reported that port operations were suspended
        after severe weather affected the harbour. The incident
        disrupted cargo movement across the region and affected
        several commercial shipping activities.

        Port authorities confirmed that vessel movements were
        temporarily restricted while safety inspections were
        conducted. Shipping companies were advised to monitor
        official operational updates before scheduling additional
        cargo movements.

        Local officials are assessing the condition of port
        infrastructure and reviewing the impact on cargo handling.
        Maritime operators are coordinating with terminal
        representatives to understand the operational situation.

        The suspension has created uncertainty for businesses
        dependent on maritime transportation. Logistics companies
        are reviewing shipment schedules and communicating with
        customers about possible changes to delivery arrangements.

        Further information about the duration of the suspension
        and the number of affected shipments has not yet been
        confirmed. Authorities stated that additional updates
        would be published after the safety assessment is complete.

        The report describes a current operational interruption
        involving port activities. It does not identify specific
        suppliers, affected commodities or individual customer
        orders. Those relationships require additional evidence.
        """
    }

    incident = {
        "incident_type": "PORT_DISRUPTION",
        "title": "Confirmed port disruption",
        "evidence": [],
    }

    assessment = SupplyChainImpactAssessment(
        assessment_status=ASSESSMENT_COMPLETED,
        overall_outcome=CONFIRMED_SUPPLY_CHAIN_IMPACT,
        qualifies_as_incident=True,
        reason_codes=["CONFIRMED_OPERATIONAL_IMPACT"],
        confidence="HIGH",
    )

    class CountingExtractionService(FakeExtractionService):
        def __init__(self, incidents):
            super().__init__(incidents)
            self.call_count = 0

        def extract(self, title, article_text):
            self.call_count += 1
            return super().extract(title, article_text)

    incident_repository = FakeIncidentRepository()
    extraction_service = CountingExtractionService([incident])
    impact_service = FakeImpactAssessmentService(assessment)

    service = create_pipeline(
        content,
        incident_repository,
        extraction_service=extraction_service,
        impact_assessment_service=impact_service,
    )

    first = service.process_article(20)
    second = service.process_article(20)

    assert first["status"] == "INCIDENTS_SAVED"
    assert first["incident_count"] == 1

    assert second["reused"] is True
    assert second["run_id"] == first["run_id"]

    assert extraction_service.call_count == 1
    assert len(impact_service.assessed_incidents) == 1
    assert len(incident_repository.incidents) == 1
