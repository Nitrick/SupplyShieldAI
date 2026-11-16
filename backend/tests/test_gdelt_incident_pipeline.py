
from app.services.gdelt.incident_pipeline_service import (
    GdeltIncidentPipelineService,
)


class FakeContentRepository:

    def __init__(self, content):
        self.content = content

    def get_content(self, article_id):
        return self.content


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


def test_process_article_saves_incident():
    content_repository = FakeContentRepository({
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
    })

    incident_repository = FakeIncidentRepository()

    service = GdeltIncidentPipelineService(
        content_repository,
        incident_repository,
    )

    result = service.process_article(1)

    assert result["status"] == "INCIDENTS_SAVED"
    assert result["incident_count"] >= 1
    assert len(incident_repository.incidents) >= 1


def test_missing_content_is_not_processed():
    incident_repository = FakeIncidentRepository()

    service = GdeltIncidentPipelineService(
        FakeContentRepository(None),
        incident_repository,
    )

    result = service.process_article(999)

    assert result["status"] == "CONTENT_NOT_FOUND"
    assert result["incident_count"] == 0
    assert len(incident_repository.incidents) == 0


def test_low_quality_content_is_not_processed():
    incident_repository = FakeIncidentRepository()

    service = GdeltIncidentPipelineService(
        FakeContentRepository({
            "title": "Port closure",
            "extracted_text": "Port closed.",
        }),
        incident_repository,
    )

    result = service.process_article(1)

    assert result["status"] == "QUALITY_REVIEW_REQUIRED"
    assert result["incident_count"] == 0
    assert len(incident_repository.incidents) == 0


def test_unrelated_article_does_not_create_incident():
    incident_repository = FakeIncidentRepository()

    service = GdeltIncidentPipelineService(
        FakeContentRepository({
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
        }),
        incident_repository,
    )

    result = service.process_article(1)

    assert result["status"] == "NO_INCIDENTS_FOUND"
    assert result["incident_count"] == 0
    assert len(incident_repository.incidents) == 0
