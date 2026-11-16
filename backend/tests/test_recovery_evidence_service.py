
import pytest

from app.schemas.recovery_evidence import (
    AvailabilityStatus,
    EvidenceState,
)
from app.services.recovery.evidence_service import EvidenceService


GLOBAL_ID = "global-document-001"
RELIABLE_ID = "reliable-document-001"
ADVANCED_ID = "advanced-document-001"


def make_chunk(document_id, filename, content, chunk_id):
    return {
        "document_id": document_id,
        "chunk_id": chunk_id,
        "filename": filename,
        "chunk_index": 0,
        "page_number": None,
        "content": content,
        # Full-document scanning does not use similarity metadata.
        "distance": None,
        "similarity": None,
    }


class FakeDocumentRepository:
    """Test double for complete indexed-document inspection."""

    def __init__(self, documents):
        self.documents = documents
        self.call_count = 0

    def list_indexed_documents_with_chunks(self):
        self.call_count += 1
        return self.documents


def make_documents(chunks):
    """Group chunks into the same structure returned by DocumentRepository."""
    documents = {}

    for chunk in chunks:
        document_id = chunk["document_id"]

        if document_id not in documents:
            documents[document_id] = {
                "document_id": document_id,
                "filename": chunk["filename"],
                "index_status": "INDEXED",
                "chunks": [],
            }

        documents[document_id]["chunks"].append(chunk)

    return list(documents.values())


@pytest.fixture
def supplier_chunks():
    return [
        make_chunk(
            GLOBAL_ID,
            "supplier-policy.txt",
            """SUPPLIER POLICY

Supplier: Global Raw Materials Ltd
Material: Industrial Steel
Standard Lead Time: 10 days
Expedited Lead Time: 5 days
Minimum Order Quantity: 100 kg""",
            "global-chunk-001",
        ),
        make_chunk(
            RELIABLE_ID,
            "reliable-components-policy.txt",
            """SUPPLIER POLICY

Supplier: Reliable Components Inc
Material: Industrial Steel
Standard Lead Time: 7 days
Expedited Lead Time: 4 days
Minimum Order Quantity: 200 kg
Expedited Order Availability: Subject to stock confirmation
Delivery Region: India and Europe""",
            "reliable-chunk-001",
        ),
        make_chunk(
            ADVANCED_ID,
            "advanced-industrial-policy.txt",
            """SUPPLIER POLICY

Supplier: Advanced Industrial Supplies
Material: Industrial Steel
Standard Lead Time: 12 days
Expedited Lead Time: 6 days
Minimum Order Quantity: 50 kg
Expedited Order Availability: Available for confirmed orders
Delivery Region: India""",
            "advanced-chunk-001",
        ),
    ]


@pytest.fixture
def evidence_service(supplier_chunks):
    repository = FakeDocumentRepository(
        make_documents(supplier_chunks)
    )

    service = EvidenceService(
        document_repository=repository
    )

    service.test_repository = repository

    return service


def test_extracts_all_three_supplier_policies(evidence_service):
    suppliers = evidence_service.extract_supplier_evidence()

    assert len(suppliers) == 3

    names = {
        supplier.supplier_name.value
        for supplier in suppliers
    }

    assert names == {
        "Global Raw Materials Ltd",
        "Reliable Components Inc",
        "Advanced Industrial Supplies",
    }


def test_extracts_global_raw_materials(evidence_service):
    suppliers = evidence_service.extract_supplier_evidence()

    supplier = next(
        item for item in suppliers
        if item.supplier_name.value == "Global Raw Materials Ltd"
    )

    assert supplier.standard_lead_time_days.value == 10
    assert supplier.expedited_lead_time_days.value == 5
    assert supplier.minimum_order_quantity.value == 100
    assert supplier.unit.value == "kg"

    assert supplier.expedited_availability.state == (
        EvidenceState.MISSING
    )

    assert supplier.expedited_condition.state == (
        EvidenceState.MISSING
    )

    assert supplier.delivery_regions.state == (
        EvidenceState.MISSING
    )


def test_extracts_reliable_components_conditions(evidence_service):
    suppliers = evidence_service.extract_supplier_evidence()

    supplier = next(
        item for item in suppliers
        if item.supplier_name.value == "Reliable Components Inc"
    )

    assert supplier.standard_lead_time_days.value == 7
    assert supplier.expedited_lead_time_days.value == 4
    assert supplier.minimum_order_quantity.value == 200

    assert supplier.expedited_availability.value == (
        AvailabilityStatus.CONDITIONAL
    )

    assert supplier.expedited_condition.value == (
        "Subject to stock confirmation"
    )

    assert supplier.delivery_regions.value == [
        "India",
        "Europe",
    ]


def test_extracts_advanced_industrial_conditions(evidence_service):
    suppliers = evidence_service.extract_supplier_evidence()

    supplier = next(
        item for item in suppliers
        if item.supplier_name.value == "Advanced Industrial Supplies"
    )

    assert supplier.standard_lead_time_days.value == 12
    assert supplier.expedited_lead_time_days.value == 6
    assert supplier.minimum_order_quantity.value == 50

    assert supplier.expedited_availability.value == (
        AvailabilityStatus.CONDITIONAL
    )

    assert supplier.expedited_condition.value == (
        "Available for confirmed orders"
    )

    assert supplier.delivery_regions.value == ["India"]


def test_evidence_preserves_exact_source_reference(evidence_service):
    suppliers = evidence_service.extract_supplier_evidence()

    supplier = next(
        item for item in suppliers
        if item.supplier_name.value == "Reliable Components Inc"
    )

    reference = (
        supplier.expedited_lead_time_days.references[0]
    )

    assert reference.document_id == RELIABLE_ID
    assert reference.chunk_id == "reliable-chunk-001"
    assert reference.filename == "reliable-components-policy.txt"

    assert reference.source_text == (
        "Expedited Lead Time: 4 days"
    )

    assert reference.field_name == "expedited_lead_time_days"


def test_full_document_scan_does_not_fabricate_retrieval_distance(
    evidence_service,
):
    suppliers = evidence_service.extract_supplier_evidence()

    supplier = next(
        item for item in suppliers
        if item.supplier_name.value == "Reliable Components Inc"
    )

    reference = supplier.standard_lead_time_days.references[0]

    assert reference.document_id == RELIABLE_ID
    assert reference.chunk_id == "reliable-chunk-001"
    assert reference.retrieval_distance is None


def test_conflicting_lead_times_are_not_silently_selected(
    supplier_chunks,
):
    supplier_chunks.append(
        make_chunk(
            RELIABLE_ID,
            "reliable-components-policy.txt",
            "Standard Lead Time: 9 days",
            "reliable-chunk-002",
        )
    )

    service = EvidenceService(
        document_repository=FakeDocumentRepository(
            make_documents(supplier_chunks)
        )
    )

    suppliers = service.extract_supplier_evidence()

    supplier = next(
        item for item in suppliers
        if item.supplier_id == RELIABLE_ID
    )

    assert supplier.standard_lead_time_days.state == (
        EvidenceState.CONFLICTING
    )

    assert supplier.standard_lead_time_days.value is None

    assert len(
        supplier.standard_lead_time_days.references
    ) == 2


def test_unrecognized_availability_is_ambiguous():
    chunks = [
        make_chunk(
            "supplier-unknown-001",
            "unknown-policy.txt",
            """SUPPLIER POLICY
Supplier: Unknown Supplier
Expedited Order Availability: Depends on operational conditions""",
            "unknown-chunk-001",
        )
    ]

    service = EvidenceService(
        document_repository=FakeDocumentRepository(
            make_documents(chunks)
        )
    )

    suppliers = service.extract_supplier_evidence()

    assert len(suppliers) == 1

    supplier = suppliers[0]

    assert supplier.expedited_availability.state == (
        EvidenceState.AMBIGUOUS
    )


def test_non_supplier_documents_are_ignored():
    chunks = [
        make_chunk(
            "general-document-001",
            "general-notes.txt",
            "This is general supply chain information.",
            "general-chunk-001",
        )
    ]

    service = EvidenceService(
        document_repository=FakeDocumentRepository(
            make_documents(chunks)
        )
    )

    assert service.extract_supplier_evidence() == []


def test_extraction_scans_indexed_document_repository(
    evidence_service,
):
    suppliers, coverage = (
        evidence_service.extract_supplier_evidence_with_coverage()
    )

    assert evidence_service.test_repository.call_count == 1

    assert len(suppliers) == 3

    assert coverage.indexed_documents_total == 3
    assert coverage.indexed_documents_scanned == 3
    assert coverage.supplier_documents_identified == 3
    assert coverage.documents_without_chunks == 0

    assert coverage.all_indexed_documents_scanned is True
    assert coverage.warnings == []


def test_non_supplier_indexed_documents_are_scanned_but_not_evaluated(
    supplier_chunks,
):
    supplier_chunks.append(
        make_chunk(
            "general-document-001",
            "general-notes.txt",
            "General supply chain information without supplier details.",
            "general-chunk-001",
        )
    )

    service = EvidenceService(
        document_repository=FakeDocumentRepository(
            make_documents(supplier_chunks)
        )
    )

    suppliers, coverage = (
        service.extract_supplier_evidence_with_coverage()
    )

    assert len(suppliers) == 3
    assert coverage.indexed_documents_total == 4
    assert coverage.indexed_documents_scanned == 4
    assert coverage.supplier_documents_identified == 3
    assert coverage.documents_without_chunks == 0
    assert coverage.all_indexed_documents_scanned is True


def test_indexed_document_without_chunks_is_reported(
    supplier_chunks,
):
    documents = make_documents(supplier_chunks)

    documents.append({
        "document_id": "empty-document-001",
        "filename": "empty-policy.txt",
        "index_status": "INDEXED",
        "chunks": [],
    })

    service = EvidenceService(
        document_repository=FakeDocumentRepository(documents)
    )

    suppliers, coverage = (
        service.extract_supplier_evidence_with_coverage()
    )

    assert len(suppliers) == 3
    assert coverage.indexed_documents_total == 4
    assert coverage.indexed_documents_scanned == 4
    assert coverage.supplier_documents_identified == 3
    assert coverage.documents_without_chunks == 1
    assert coverage.all_indexed_documents_scanned is True
    assert len(coverage.warnings) == 1


def test_moq_and_unit_have_correct_evidence_field_names(
    evidence_service,
):
    suppliers = evidence_service.extract_supplier_evidence()

    supplier = next(
        item for item in suppliers
        if item.supplier_name.value == "Global Raw Materials Ltd"
    )

    moq_reference = supplier.minimum_order_quantity.references[0]
    unit_reference = supplier.unit.references[0]

    assert moq_reference.field_name == "minimum_order_quantity"
    assert unit_reference.field_name == "unit"

    assert moq_reference.source_text == "Minimum Order Quantity: 100 kg"
    assert unit_reference.source_text == moq_reference.source_text

    assert moq_reference.document_id == unit_reference.document_id
    assert moq_reference.chunk_id == unit_reference.chunk_id


def test_ambiguous_moq_preserves_unit_evidence_state():
    chunks = [
        make_chunk(
            "supplier-ambiguous-001",
            "ambiguous-policy.txt",
            """SUPPLIER POLICY
Supplier: Ambiguous Supplier
Minimum Order Quantity: approximately 100 kg""",
            "ambiguous-chunk-001",
        )
    ]

    service = EvidenceService(
        document_repository=FakeDocumentRepository(
            make_documents(chunks)
        )
    )

    supplier = service.extract_supplier_evidence()[0]

    assert supplier.minimum_order_quantity.state == EvidenceState.AMBIGUOUS
    assert supplier.unit.state == EvidenceState.AMBIGUOUS

    assert supplier.minimum_order_quantity.value is None
    assert supplier.unit.value is None

    assert supplier.unit.references[0].field_name == "unit"
    assert supplier.unit.references[0].source_text == (
        "Minimum Order Quantity: approximately 100 kg"
    )


def test_conflicting_moq_preserves_unit_conflict():
    chunks = [
        make_chunk(
            "supplier-conflict-001",
            "conflict-policy.txt",
            """SUPPLIER POLICY
Supplier: Conflict Supplier
Minimum Order Quantity: 100 kg""",
            "conflict-chunk-001",
        ),
        make_chunk(
            "supplier-conflict-001",
            "conflict-policy.txt",
            "Minimum Order Quantity: 200 kg",
            "conflict-chunk-002",
        ),
    ]

    service = EvidenceService(
        document_repository=FakeDocumentRepository(
            make_documents(chunks)
        )
    )

    supplier = service.extract_supplier_evidence()[0]

    assert (
        supplier.minimum_order_quantity.state
        == EvidenceState.CONFLICTING
    )
    assert supplier.unit.state == EvidenceState.CONFLICTING

    assert supplier.minimum_order_quantity.value is None
    assert supplier.unit.value is None

    assert len(supplier.minimum_order_quantity.references) == 2
    assert len(supplier.unit.references) == 2

    assert all(
        reference.field_name == "unit"
        for reference in supplier.unit.references
    )


def test_moq_and_unit_references_preserve_source_metadata(
    evidence_service,
):
    supplier = next(
        item
        for item in evidence_service.extract_supplier_evidence()
        if item.supplier_name.value == "Global Raw Materials Ltd"
    )

    moq_reference = supplier.minimum_order_quantity.references[0]
    unit_reference = supplier.unit.references[0]

    assert moq_reference.filename == unit_reference.filename
    assert moq_reference.page_number == unit_reference.page_number

    assert moq_reference.document_id == unit_reference.document_id
    assert moq_reference.chunk_id == unit_reference.chunk_id

    assert moq_reference.retrieval_distance is None
    assert unit_reference.retrieval_distance is None

    assert moq_reference.field_name == "minimum_order_quantity"
    assert unit_reference.field_name == "unit"
