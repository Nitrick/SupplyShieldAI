
import pytest

from app.schemas.recovery_evidence import (
    AvailabilityStatus,
    EvidenceState,
)

from app.schemas.recovery_evaluation import (
    EvidenceCoverage,
    InvalidSupplierDocument,
)
from pydantic import ValidationError
from datetime import date
from decimal import Decimal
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


def test_non_indexed_documents_are_not_current_recovery_evidence():
    current_chunk = make_chunk(
        "current-supplier-001",
        "current-policy.txt",
        "Supplier: Current Supplier",
        "current-chunk-001",
    )
    stale_chunk = make_chunk(
        "stale-supplier-001",
        "stale-policy.txt",
        "Supplier: Stale Supplier",
        "stale-chunk-001",
    )

    class FakeRepository:
        def list_indexed_documents_with_chunks(self):
            return [
                {
                    "document_id": "current-supplier-001",
                    "index_status": "INDEXED",
                    "chunks": [current_chunk],
                },
                {
                    "document_id": "stale-supplier-001",
                    "index_status": "PENDING",
                    "chunks": [stale_chunk],
                },
            ]

    suppliers, coverage = EvidenceService(
        document_repository=FakeRepository()
    ).extract_supplier_evidence_with_coverage()

    assert [supplier.supplier_id for supplier in suppliers] == [
        "current-supplier-001"
    ]
    assert coverage.indexed_documents_total == 1
    assert coverage.indexed_documents_scanned == 1
    assert coverage.supplier_documents_identified == 1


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


def test_empty_indexed_document_set_is_reported_as_unavailable_evidence():
    class FakeRepository:
        def list_indexed_documents_with_chunks(self):
            return []

    suppliers, coverage = EvidenceService(
        document_repository=FakeRepository()
    ).extract_supplier_evidence_with_coverage()

    assert suppliers == []
    assert coverage.indexed_documents_total == 0
    assert coverage.indexed_documents_scanned == 0
    assert coverage.all_indexed_documents_scanned is True
    assert any(
        "No indexed documents" in warning
        for warning in coverage.warnings
    )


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


def test_extracts_fractional_moq_with_decimal_precision():
    chunks = [
        make_chunk(
            "fractional-supplier-001",
            "fractional-policy.txt",
            """SUPPLIER POLICY
Supplier: Fractional Supplier
Material: Industrial Compound
Minimum Order Quantity: 12.5 kg""",
            "fractional-chunk-001",
        )
    ]

    service = EvidenceService(
        document_repository=FakeDocumentRepository(
            make_documents(chunks)
        )
    )

    supplier = service.extract_supplier_evidence()[0]

    assert supplier.minimum_order_quantity.value == Decimal("12.5")
    assert supplier.unit.value == "kg"

    reference = supplier.minimum_order_quantity.references[0]

    assert reference.document_id == "fractional-supplier-001"
    assert reference.chunk_id == "fractional-chunk-001"
    assert reference.source_text == "Minimum Order Quantity: 12.5 kg"


def test_extracts_fractional_moq_with_multiple_decimal_places():
    chunks = [
        make_chunk(
            "fractional-supplier-002",
            "fractional-policy.txt",
            """Supplier: Precision Supplier
Minimum Order Quantity: 125.25 units""",
            "fractional-chunk-002",
        )
    ]

    service = EvidenceService(
        document_repository=FakeDocumentRepository(
            make_documents(chunks)
        )
    )

    supplier = service.extract_supplier_evidence()[0]

    assert supplier.minimum_order_quantity.value == Decimal("125.25")
    assert supplier.unit.value == "units"


def test_extracts_policy_provenance_metadata():
    chunks = [
        make_chunk(
            "policy-supplier-001",
            "supplier-policy.txt",
            """SUPPLIER POLICY
Supplier: Policy Supplier
Policy Version: 2.1
Effective From: 2026-01-01
Effective To: 2026-12-31""",
            "policy-chunk-001",
        )
    ]

    service = EvidenceService(
        document_repository=FakeDocumentRepository(
            make_documents(chunks)
        )
    )

    supplier = service.extract_supplier_evidence()[0]

    assert supplier.policy_version.value == "2.1"
    assert supplier.effective_from.value == date(2026, 1, 1)
    assert supplier.effective_to.value == date(2026, 12, 31)

    assert supplier.policy_version.references[0].field_name == (
        "policy_version"
    )
    assert supplier.effective_from.references[0].field_name == (
        "effective_from"
    )
    assert supplier.effective_to.references[0].field_name == (
        "effective_to"
    )


def test_conflicting_policy_versions_are_not_silently_selected():
    chunks = [
        make_chunk(
            "policy-conflict-001",
            "supplier-policy.txt",
            """Supplier: Policy Conflict Supplier
Policy Version: 1.0""",
            "policy-chunk-001",
        ),
        make_chunk(
            "policy-conflict-001",
            "supplier-policy.txt",
            "Policy Version: 2.0",
            "policy-chunk-002",
        ),
    ]

    service = EvidenceService(
        document_repository=FakeDocumentRepository(
            make_documents(chunks)
        )
    )

    supplier = service.extract_supplier_evidence()[0]

    assert supplier.policy_version.state == EvidenceState.CONFLICTING
    assert supplier.policy_version.value is None
    assert len(supplier.policy_version.references) == 2


def test_invalid_policy_date_is_ambiguous():
    chunks = [
        make_chunk(
            "policy-date-001",
            "supplier-policy.txt",
            """Supplier: Date Supplier
Effective From: 03/04/2026""",
            "policy-date-chunk-001",
        )
    ]

    service = EvidenceService(
        document_repository=FakeDocumentRepository(
            make_documents(chunks)
        )
    )

    supplier = service.extract_supplier_evidence()[0]

    assert supplier.effective_from.state == EvidenceState.AMBIGUOUS
    assert supplier.effective_from.value is None

    reference = supplier.effective_from.references[0]

    assert reference.chunk_id == "policy-date-chunk-001"
    assert reference.source_text == "Effective From: 03/04/2026"


def test_missing_policy_metadata_remains_missing(evidence_service):
    supplier = evidence_service.extract_supplier_evidence()[0]

    assert supplier.policy_version.state == EvidenceState.MISSING
    assert supplier.effective_from.state == EvidenceState.MISSING
    assert supplier.effective_to.state == EvidenceState.MISSING


def test_identical_policy_version_preserves_all_references():
    chunks = [
        make_chunk(
            "policy-repeat-001",
            "supplier-policy.txt",
            """Supplier: Repeat Supplier
Policy Version: 2.0""",
            "policy-repeat-chunk-001",
        ),
        make_chunk(
            "policy-repeat-001",
            "supplier-policy.txt",
            "Policy Version: 2.0",
            "policy-repeat-chunk-002",
        ),
    ]

    service = EvidenceService(
        document_repository=FakeDocumentRepository(
            make_documents(chunks)
        )
    )

    supplier = service.extract_supplier_evidence()[0]

    assert supplier.policy_version.state == EvidenceState.EXPLICIT
    assert supplier.policy_version.value == "2.0"
    assert len(supplier.policy_version.references) == 2

    assert {
        reference.chunk_id
        for reference in supplier.policy_version.references
    } == {
        "policy-repeat-chunk-001",
        "policy-repeat-chunk-002",
    }


def test_same_moq_with_different_units_is_conflicting():
    chunks = [
        make_chunk(
            "policy-unit-conflict-001",
            "supplier-policy.txt",
            """Supplier: Unit Conflict Supplier
Minimum Order Quantity: 100 kg""",
            "unit-conflict-chunk-001",
        ),
        make_chunk(
            "policy-unit-conflict-001",
            "supplier-policy.txt",
            "Minimum Order Quantity: 100 units",
            "unit-conflict-chunk-002",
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
    assert supplier.minimum_order_quantity.value is None
    assert supplier.unit.state == EvidenceState.CONFLICTING
    assert supplier.unit.value is None


def test_conflicting_effective_dates_preserve_references():
    chunks = [
        make_chunk(
            "policy-date-conflict-001",
            "supplier-policy.txt",
            """Supplier: Date Conflict Supplier
Effective From: 2026-01-01""",
            "date-conflict-chunk-001",
        ),
        make_chunk(
            "policy-date-conflict-001",
            "supplier-policy.txt",
            "Effective From: 2026-02-01",
            "date-conflict-chunk-002",
        ),
    ]

    service = EvidenceService(
        document_repository=FakeDocumentRepository(
            make_documents(chunks)
        )
    )

    supplier = service.extract_supplier_evidence()[0]

    assert supplier.effective_from.state == EvidenceState.CONFLICTING
    assert supplier.effective_from.value is None
    assert len(supplier.effective_from.references) == 2


def test_invalid_policy_document_does_not_abort_other_supplier_extraction(
    evidence_service,
    supplier_chunks,
):
    invalid_chunks = [
        {
            **supplier_chunks[0],
            "document_id": "invalid-document",
            "chunk_id": "invalid-chunk",
            "content": (
                supplier_chunks[0]["content"]
                + "\nPolicy Version: 1.0"
                + "\nEffective From: 2026-12-31"
                + "\nEffective To: 2026-01-01"
            ),
        }
    ]

    valid_chunks = [
        {
            **supplier_chunks[0],
            "document_id": "valid-document",
            "chunk_id": "valid-chunk",
            "content": (
                supplier_chunks[0]["content"]
                .replace("Supplier:", "Supplier:", 1)
                + "\nPolicy Version: 2.0"
            ),
        }
    ]

    class FakeRepository:
        def list_indexed_documents_with_chunks(self):
            return [
                {
                    "document_id": "invalid-document",
                    "chunks": invalid_chunks,
                },
                {
                    "document_id": "valid-document",
                    "chunks": valid_chunks,
                },
            ]

    service = EvidenceService(
        document_repository=FakeRepository()
    )

    suppliers, coverage = (
        service.extract_supplier_evidence_with_coverage()
    )

    assert len(suppliers) == 1
    assert suppliers[0].supplier_id == "valid-document"

    assert coverage.supplier_documents_identified == 2
    assert len(coverage.invalid_supplier_documents) == 1

    invalid_document = coverage.invalid_supplier_documents[0]

    assert invalid_document.document_id == "invalid-document"
    assert "effective_to" in invalid_document.reason

    assert any(
        "failed evidence validation" in warning
        for warning in coverage.warnings
    )


def test_invalid_supplier_document_coverage_preserves_document_identity():
    from app.schemas.recovery_evaluation import (
        EvidenceCoverage,
        InvalidSupplierDocument,
    )

    coverage = EvidenceCoverage(
        indexed_documents_total=2,
        indexed_documents_scanned=2,
        supplier_documents_identified=1,
        documents_without_chunks=0,
        all_indexed_documents_scanned=True,
        invalid_supplier_documents=[
            InvalidSupplierDocument(
                document_id="invalid-policy-001",
                reason="effective_to cannot be earlier than effective_from.",
            )
        ],
    )

    assert len(coverage.invalid_supplier_documents) == 1
    assert (
        coverage.invalid_supplier_documents[0].document_id
        == "invalid-policy-001"
    )


def test_evidence_coverage_rejects_inconsistent_document_counts():
    with pytest.raises(
        ValidationError,
        match="cannot exceed scanned documents",
    ):
        EvidenceCoverage(
            indexed_documents_total=3,
            indexed_documents_scanned=3,
            supplier_documents_identified=3,
            documents_without_chunks=1,
            all_indexed_documents_scanned=True,
        )


def test_evidence_coverage_rejects_too_many_invalid_supplier_documents():
    with pytest.raises(
        ValidationError,
        match="Invalid supplier documents cannot exceed",
    ):
        EvidenceCoverage(
            indexed_documents_total=3,
            indexed_documents_scanned=3,
            supplier_documents_identified=1,
            documents_without_chunks=1,
            all_indexed_documents_scanned=True,
            invalid_supplier_documents=[
                InvalidSupplierDocument(
                    document_id="invalid-001",
                    reason="Invalid policy dates.",
                ),
                InvalidSupplierDocument(
                    document_id="invalid-002",
                    reason="Invalid MOQ.",
                ),
            ],
        )


def test_malformed_chunk_marks_entire_document_unreadable():
    valid_chunk = {
        "document_id": "supplier-malformed-001",
        "chunk_id": "supplier-valid-chunk",
        "filename": "supplier-policy.txt",
        "content": "Supplier: Malformed Supplier",
        "page_number": 1,
    }

    malformed_chunk = {
        "document_id": "supplier-malformed-001",
        "chunk_id": "supplier-invalid-chunk",
        "filename": "supplier-policy.txt",
        "content": None,
        "page_number": 2,
    }

    class FakeRepository:
        def list_indexed_documents_with_chunks(self):
            return [
                {
                    "document_id": "supplier-malformed-001",
                    "chunks": [valid_chunk, malformed_chunk],
                }
            ]

    service = EvidenceService(
        document_repository=FakeRepository()
    )

    suppliers, coverage = (
        service.extract_supplier_evidence_with_coverage()
    )

    assert suppliers == []
    assert coverage.indexed_documents_total == 1
    assert coverage.indexed_documents_scanned == 1
    assert coverage.supplier_documents_identified == 0
    assert len(coverage.unreadable_documents) == 1

    unreadable = coverage.unreadable_documents[0]

    assert unreadable.document_id == "supplier-malformed-001"
    assert unreadable.chunk_id == "supplier-invalid-chunk"
    assert "content" in unreadable.reason.lower()


def test_chunk_with_mismatched_document_id_is_unreadable():
    chunk = {
        "document_id": "different-document",
        "chunk_id": "mismatched-chunk",
        "filename": "supplier-policy.txt",
        "content": "Supplier: Mismatched Supplier",
        "page_number": 1,
    }

    class FakeRepository:
        def list_indexed_documents_with_chunks(self):
            return [
                {
                    "document_id": "parent-document",
                    "chunks": [chunk],
                }
            ]

    service = EvidenceService(
        document_repository=FakeRepository()
    )

    suppliers, coverage = (
        service.extract_supplier_evidence_with_coverage()
    )

    assert suppliers == []
    assert coverage.supplier_documents_identified == 0
    assert len(coverage.unreadable_documents) == 1
    assert (
        coverage.unreadable_documents[0].document_id
        == "parent-document"
    )


def test_boolean_page_number_is_rejected():
    chunk = {
        "document_id": "supplier-page-001",
        "chunk_id": "supplier-page-chunk",
        "filename": "supplier-policy.txt",
        "content": "Supplier: Page Number Supplier",
        "page_number": True,
    }

    class FakeRepository:
        def list_indexed_documents_with_chunks(self):
            return [
                {
                    "document_id": "supplier-page-001",
                    "chunks": [chunk],
                }
            ]

    service = EvidenceService(
        document_repository=FakeRepository()
    )

    suppliers, coverage = (
        service.extract_supplier_evidence_with_coverage()
    )

    assert suppliers == []
    assert len(coverage.unreadable_documents) == 1
    assert "page number" in (
        coverage.unreadable_documents[0].reason.lower()
    )


def test_duplicate_chunk_id_makes_document_unreadable():
    chunks = [
        {
            "document_id": "duplicate-chunk-document",
            "chunk_id": "duplicate-chunk",
            "filename": "supplier-policy.txt",
            "chunk_index": 0,
            "page_number": 1,
            "content": "Supplier: Duplicate Chunk Supplier",
        },
        {
            "document_id": "duplicate-chunk-document",
            "chunk_id": "duplicate-chunk",
            "filename": "supplier-policy.txt",
            "chunk_index": 1,
            "page_number": 2,
            "content": "Material: Industrial Steel",
        },
    ]

    class FakeRepository:
        def list_indexed_documents_with_chunks(self):
            return [
                {
                    "document_id": "duplicate-chunk-document",
                    "chunks": chunks,
                }
            ]

    suppliers, coverage = EvidenceService(
        document_repository=FakeRepository()
    ).extract_supplier_evidence_with_coverage()

    assert suppliers == []
    assert len(coverage.unreadable_documents) == 1
    assert "duplicated" in coverage.unreadable_documents[0].reason


@pytest.mark.parametrize(
    "metadata_name,metadata_value",
    [
        ("chunk_index", -1),
        ("chunk_index", True),
        ("distance", -0.1),
        ("distance", float("inf")),
        ("similarity", "not-a-number"),
    ],
)
def test_invalid_chunk_provenance_metadata_makes_document_unreadable(
    metadata_name,
    metadata_value,
):
    chunk = {
        "document_id": "invalid-provenance-document",
        "chunk_id": "invalid-provenance-chunk",
        "filename": "supplier-policy.txt",
        "chunk_index": 0,
        "page_number": 1,
        "content": "Supplier: Invalid Provenance Supplier",
        "distance": None,
        "similarity": None,
    }
    chunk[metadata_name] = metadata_value

    class FakeRepository:
        def list_indexed_documents_with_chunks(self):
            return [
                {
                    "document_id": "invalid-provenance-document",
                    "chunks": [chunk],
                }
            ]

    suppliers, coverage = EvidenceService(
        document_repository=FakeRepository()
    ).extract_supplier_evidence_with_coverage()

    assert suppliers == []
    assert len(coverage.unreadable_documents) == 1
    assert metadata_name.replace("_", " ") in (
        coverage.unreadable_documents[0].reason.lower()
    )


def test_valid_supplier_is_extracted_when_another_document_is_unreadable(
    supplier_chunks,
):
    valid_chunks = [
        supplier_chunks[0]
    ]

    malformed_chunks = [
        {
            "document_id": "malformed-document",
            "chunk_id": "malformed-chunk",
            "filename": "malformed-policy.txt",
            "content": None,
            "page_number": 1,
        }
    ]

    class FakeRepository:
        def list_indexed_documents_with_chunks(self):
            return [
                {
                    "document_id": valid_chunks[0]["document_id"],
                    "chunks": valid_chunks,
                },
                {
                    "document_id": "malformed-document",
                    "chunks": malformed_chunks,
                },
            ]

    service = EvidenceService(
        document_repository=FakeRepository()
    )

    suppliers, coverage = (
        service.extract_supplier_evidence_with_coverage()
    )

    assert len(suppliers) == 1
    assert coverage.indexed_documents_total == 2
    assert coverage.indexed_documents_scanned == 2
    assert coverage.supplier_documents_identified == 1
    assert len(coverage.unreadable_documents) == 1
    assert (
        coverage.unreadable_documents[0].document_id
        == "malformed-document"
    )
