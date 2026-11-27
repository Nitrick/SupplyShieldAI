
import math
import re
from datetime import date
from decimal import Decimal
from typing import Callable, TypeVar
from pydantic import ValidationError

from app.schemas.recovery_evidence import (
    AvailabilityStatus,
    EvidenceReference,
    EvidenceState,
    FieldEvidence,
    SupplierEvidence,
)
from app.repositories.rag.document_repository import DocumentRepository
from app.schemas.recovery_evaluation import (
    EvidenceCoverage,
    InvalidSupplierDocument,
    UnreadableDocument,
)

T = TypeVar("T")


class EvidenceService:
    """
    Converts retrieved supplier policy chunks into structured,
    source-traceable SupplierEvidence models.

    Extraction is deterministic. It does not use an LLM or infer
    supplier facts that are absent from the source documents.
    """

    FIELD_PATTERNS = {
        "supplier_name": r"^Supplier\s*:\s*(.*?)\s*$",
        "material_name": r"^Material\s*:\s*(.*?)\s*$",
        "standard_lead_time_days": (
            r"^Standard Lead Time\s*:\s*(.*?)\s*$"
        ),
        "expedited_lead_time_days": (
            r"^Expedited Lead Time\s*:\s*(.*?)\s*$"
        ),
        "minimum_order_quantity": (
            r"^Minimum Order Quantity\s*:\s*(.*?)\s*$"
        ),
        "expedited_availability": (
            r"^Expedited Order Availability\s*:\s*(.*?)\s*$"
        ),
        "delivery_regions": (
            r"^Delivery Region\s*:\s*(.*?)\s*$"
        ),
        "policy_version": (
            r"^Policy Version\s*:\s*(.*?)\s*$"
        ),
        "effective_from": (
            r"^Effective From\s*:\s*(.*?)\s*$"
        ),
        "effective_to": (
            r"^Effective To\s*:\s*(.*?)\s*$"
        ),
    }

    def __init__(
        self,
        document_repository: DocumentRepository | None = None,
    ):
        self.document_repository = document_repository

    @staticmethod
    def _reference(
        chunk: dict,
        field_name: str,
        source_text: str,
    ) -> EvidenceReference:
        return EvidenceReference(
            document_id=chunk["document_id"],
            chunk_id=chunk["chunk_id"],
            filename=chunk["filename"],
            field_name=field_name,
            source_text=source_text,
            page_number=chunk.get("page_number"),
            retrieval_distance=chunk.get("distance"),
        )

    @staticmethod
    def _normalize(value) -> str:
        if isinstance(value, list):
            return "|".join(
                str(item).strip().casefold()
                for item in value
            )

        if hasattr(value, "value"):
            return str(value.value).casefold()

        return str(value).strip().casefold()

    def _extract_field(
        self,
        chunks: list[dict],
        field_name: str,
        parser: Callable[[str], T],
    ) -> FieldEvidence[T]:
        pattern = re.compile(
            self.FIELD_PATTERNS[field_name],
            re.IGNORECASE | re.MULTILINE,
        )

        candidates = []
        ambiguous_references = []

        for chunk in chunks:
            content = chunk.get("content", "")

            for match in pattern.finditer(content):
                raw_value = match.group(1).strip()

                source_text = match.group(0).strip()

                reference = self._reference(
                    chunk,
                    field_name,
                    source_text,
                )

                try:
                    parsed_value = parser(raw_value)
                except (TypeError, ValueError):
                    ambiguous_references.append(reference)
                    continue

                candidates.append((parsed_value, reference))

        if not candidates:
            if ambiguous_references:
                return FieldEvidence[T](
                    state=EvidenceState.AMBIGUOUS,
                    references=ambiguous_references,
                    note="Source field exists but could not be parsed.",
                )

            return FieldEvidence[T](
                state=EvidenceState.MISSING,
            )

        normalized_values = {
            self._normalize(value)
            for value, _ in candidates
        }

        references = [reference for _, reference in candidates]

        if len(normalized_values) > 1 or ambiguous_references:
            return FieldEvidence[T](
                state=EvidenceState.CONFLICTING,
                references=references + ambiguous_references,
                note=(
                    "Multiple incompatible or unparseable source "
                    "statements were found."
                ),
            )

        return FieldEvidence[T](
            state=EvidenceState.EXPLICIT,
            value=candidates[0][0],
            references=references,
        )

    @staticmethod
    def _parse_text(value: str) -> str:
        if not value.strip():
            raise ValueError("Text value is empty.")

        return value.strip()

    @staticmethod
    def _parse_iso_date(value: str) -> date:
        normalized = value.strip()

        if not re.fullmatch(
            r"\d{4}-\d{2}-\d{2}",
            normalized,
        ):
            raise ValueError(
                "Date must use the YYYY-MM-DD format."
            )

        try:
            return date.fromisoformat(normalized)
        except ValueError as exc:
            raise ValueError(
                "Invalid calendar date."
            ) from exc

    @staticmethod
    def _parse_positive_days(value: str) -> int:
        match = re.fullmatch(
            r"\s*(\d+)\s+days?\s*",
            value,
            re.IGNORECASE,
        )

        if not match:
            raise ValueError("Invalid lead-time format.")

        days = int(match.group(1))

        if days <= 0:
            raise ValueError("Lead time must be positive.")

        return days

    @staticmethod
    def _parse_quantity(value: str) -> tuple[Decimal, str]:
        match = re.fullmatch(
            r"\s*(\d+(?:\.\d+)?)\s*([a-zA-Z]+)\s*",
            value,
        )

        if not match:
            raise ValueError("Invalid MOQ format.")

        quantity = Decimal(match.group(1))
        unit = match.group(2).lower()

        if not quantity.is_finite() or quantity <= Decimal("0"):
            raise ValueError("MOQ must be a finite positive quantity.")

        return quantity, unit

    @staticmethod
    def _parse_regions(value: str) -> list[str]:
        regions = [
            region.strip()
            for region in re.split(
                r"\s+and\s+|,",
                value,
                flags=re.IGNORECASE,
            )
            if region.strip()
        ]

        if not regions:
            raise ValueError("No delivery regions found.")

        return regions

    @staticmethod
    def _parse_availability(value: str) -> AvailabilityStatus:
        normalized = value.strip().casefold()

        if normalized in {"available", "in stock"}:
            return AvailabilityStatus.AVAILABLE

        if normalized in {"unavailable", "not available", "out of stock"}:
            return AvailabilityStatus.UNAVAILABLE

        if (
            "subject to" in normalized
            or "confirmation" in normalized
            or "confirmed orders" in normalized
            or "confirmed order" in normalized
        ):
            return AvailabilityStatus.CONDITIONAL

        raise ValueError("Availability wording is not recognized.")

    @staticmethod
    def _validate_document_chunks(
        document_id: str,
        chunks: object,
    ) -> tuple[bool, str | None, str | None]:
        if not isinstance(document_id, str) or not document_id.strip():
            return False, None, "Document ID is missing or invalid."

        if not isinstance(chunks, list):
            return False, None, "Document chunks are missing or invalid."

        if not chunks:
            return True, None, None

        seen_chunk_ids = set()
        for index, chunk in enumerate(chunks):
            if not isinstance(chunk, dict):
                return (
                    False,
                    None,
                    f"Chunk at position {index} is not a valid record.",
                )

            chunk_id = chunk.get("chunk_id")

            if not isinstance(chunk_id, str) or not chunk_id.strip():
                return (
                    False,
                    None,
                    f"Chunk at position {index} has an invalid chunk ID.",
                )

            if chunk_id in seen_chunk_ids:
                return (
                    False,
                    chunk_id,
                    f"Chunk {chunk_id} is duplicated within the document.",
                )

            seen_chunk_ids.add(chunk_id)

            chunk_document_id = chunk.get("document_id")

            if (
                not isinstance(chunk_document_id, str)
                or chunk_document_id != document_id
            ):
                return (
                    False,
                    chunk_id,
                    f"Chunk {chunk_id} has a missing or mismatched document ID.",
                )

            filename = chunk.get("filename")

            if not isinstance(filename, str) or not filename.strip():
                return (
                    False,
                    chunk_id,
                    f"Chunk {chunk_id} has an invalid filename.",
                )

            content = chunk.get("content")

            if not isinstance(content, str):
                return (
                    False,
                    chunk_id,
                    f"Chunk {chunk_id} has invalid content.",
                )

            page_number = chunk.get("page_number")

            if (
                page_number is not None
                and (
                    isinstance(page_number, bool)
                    or not isinstance(page_number, int)
                    or page_number <= 0
                )
            ):
                return (
                    False,
                    chunk_id,
                    f"Chunk {chunk_id} has an invalid page number.",
                )

            chunk_index = chunk.get("chunk_index")

            if (
                chunk_index is not None
                and (
                    isinstance(chunk_index, bool)
                    or not isinstance(chunk_index, int)
                    or chunk_index < 0
                )
            ):
                return (
                    False,
                    chunk_id,
                    f"Chunk {chunk_id} has an invalid chunk index.",
                )

            for metadata_name in ("distance", "similarity"):
                metadata_value = chunk.get(metadata_name)

                if metadata_value is None:
                    continue

                if (
                    isinstance(metadata_value, bool)
                    or not isinstance(metadata_value, (int, float))
                    or not math.isfinite(float(metadata_value))
                    or metadata_value < 0
                ):
                    return (
                        False,
                        chunk_id,
                        f"Chunk {chunk_id} has an invalid "
                        f"{metadata_name}.",
                    )

        return True, None, None

    def _extract_expedited_condition(
        self,
        chunks: list[dict],
    ) -> FieldEvidence[str]:
        pattern = re.compile(
            self.FIELD_PATTERNS["expedited_availability"],
            re.IGNORECASE | re.MULTILINE,
        )

        candidates = []

        for chunk in chunks:
            for match in pattern.finditer(
                chunk.get("content", "")
            ):
                raw_value = match.group(1).strip()

                normalized = raw_value.casefold()

                # A plain availability statement does not establish
                # a separate supplier condition.
                if (
                    "subject to" not in normalized
                    and "confirmation" not in normalized
                    and "confirmed order" not in normalized
                ):
                    continue

                candidates.append((
                    raw_value,
                    self._reference(
                        chunk,
                        "expedited_condition",
                        match.group(0).strip(),
                    ),
                ))

        if not candidates:
            return FieldEvidence[str](
                state=EvidenceState.MISSING,
            )

        unique_values = {
            value.casefold()
            for value, _ in candidates
        }

        references = [reference for _, reference in candidates]

        if len(unique_values) > 1:
            return FieldEvidence[str](
                state=EvidenceState.CONFLICTING,
                references=references,
                note="Supplier condition statements conflict.",
            )

        return FieldEvidence[str](
            state=EvidenceState.EXPLICIT,
            value=candidates[0][0],
            references=references,
        )

    def _build_supplier(
        self,
        document_id: str,
        chunks: list[dict],
    ) -> SupplierEvidence:
        supplier_name = self._extract_field(
            chunks,
            "supplier_name",
            self._parse_text,
        )

        material_name = self._extract_field(
            chunks,
            "material_name",
            self._parse_text,
        )

        standard_lead_time = self._extract_field(
            chunks,
            "standard_lead_time_days",
            self._parse_positive_days,
        )

        expedited_lead_time = self._extract_field(
            chunks,
            "expedited_lead_time_days",
            self._parse_positive_days,
        )

        raw_moq = self._extract_field(
            chunks,
            "minimum_order_quantity",
            self._parse_quantity,
        )

        if raw_moq.state == EvidenceState.EXPLICIT:
            moq_value, moq_unit = raw_moq.value

            minimum_order_quantity = FieldEvidence[Decimal](
                state=EvidenceState.EXPLICIT,
                value=moq_value,
                references=raw_moq.references,
            )

            unit_references = [
                reference.model_copy(
                    update={"field_name": "unit"}
                )
                for reference in raw_moq.references
            ]

            unit = FieldEvidence[str](
                state=EvidenceState.EXPLICIT,
                value=moq_unit,
                references=unit_references,
            )

        else:
            minimum_order_quantity = FieldEvidence[Decimal](
                state=raw_moq.state,
                references=raw_moq.references,
                note=raw_moq.note,
            )

            unit_references = [
                reference.model_copy(
                    update={"field_name": "unit"}
                )
                for reference in raw_moq.references
            ]

            unit = FieldEvidence[str](
                state=raw_moq.state,
                references=unit_references,
                note=raw_moq.note,
            )

        expedited_availability = self._extract_field(
            chunks,
            "expedited_availability",
            self._parse_availability,
        )

        expedited_condition = self._extract_expedited_condition(
            chunks
        )

        delivery_regions = self._extract_field(
            chunks,
            "delivery_regions",
            self._parse_regions,
        )

        policy_version = self._extract_field(
            chunks,
            "policy_version",
            self._parse_text,
        )

        effective_from = self._extract_field(
            chunks,
            "effective_from",
            self._parse_iso_date,
        )

        effective_to = self._extract_field(
            chunks,
            "effective_to",
            self._parse_iso_date,
        )

        return SupplierEvidence(
            supplier_id=document_id,
            supplier_name=supplier_name,
            material_name=material_name,
            standard_lead_time_days=standard_lead_time,
            expedited_lead_time_days=expedited_lead_time,
            minimum_order_quantity=minimum_order_quantity,
            unit=unit,
            expedited_availability=expedited_availability,
            expedited_condition=expedited_condition,
            delivery_regions=delivery_regions,
            policy_version=policy_version,
            effective_from=effective_from,
            effective_to=effective_to,
            source_document_ids=[document_id],
        )


    def extract_supplier_evidence_with_coverage(
        self,
    ) -> tuple[list[SupplierEvidence], EvidenceCoverage]:
        """
        Inspect every indexed document and extract supplier evidence.
    
        Unlike similarity-based retrieval, this method scans every stored
        chunk from every indexed document. It does not apply top_k.
        """
        if self.document_repository is None:
            raise RuntimeError(
                "DocumentRepository must be injected for complete "
                "supplier evidence extraction."
            )
    
        try:
            documents = (
                self.document_repository
                .list_indexed_documents_with_chunks()
            )
        except Exception as exc:
            raise RuntimeError(
                "Unable to inspect indexed documents for recovery evaluation."
            ) from exc

        indexed_documents = [
            document
            for document in documents
            if document.get("index_status", "INDEXED") == "INDEXED"
        ]
    
        suppliers: list[SupplierEvidence] = []
        documents_without_chunks = 0
        supplier_documents_identified = 0
        invalid_supplier_documents = []
        unreadable_documents = []
    
        for document in indexed_documents:
            document_id = document.get("document_id")
            chunks = document.get("chunks")
    
            if not isinstance(document_id, str) or not document_id.strip():
                raise ValueError(
                    "Indexed document contains a missing or invalid document ID."
                )
    
            if not isinstance(chunks, list):
                unreadable_documents.append(
                    UnreadableDocument(
                        document_id=document_id,
                        reason="Document chunks are missing or invalid.",
                    )
                )
                continue
    
            if not chunks:
                documents_without_chunks += 1
                continue
    
            is_valid, chunk_id, reason = self._validate_document_chunks(
                document_id,
                chunks,
            )
    
            if not is_valid:
                unreadable_documents.append(
                    UnreadableDocument(
                        document_id=document_id,
                        chunk_id=chunk_id,
                        reason=reason or "Document structure is invalid.",
                    )
                )
                continue
    
            combined_content = "\n".join(
                chunk["content"]
                for chunk in chunks
            )
    
            # Supplier identification is based on an explicit Supplier line.
            if not re.search(
                r"^\s*Supplier\s*:",
                combined_content,
                re.IGNORECASE | re.MULTILINE,
            ):
                continue
    
            supplier_documents_identified += 1
    
            try:
                supplier = self._build_supplier(document_id, chunks)
            except ValidationError as exc:
                error_details = []
    
                for error in exc.errors():
                    location = ".".join(
                        str(part) for part in error["loc"]
                    ) or "supplier_evidence"
    
                    error_details.append(
                        f"{location}: {error['msg']}"
                    )
    
                invalid_supplier_documents.append(
                    {
                        "document_id": document_id,
                        "reason": "; ".join(error_details),
                    }
                )
                continue
    
            suppliers.append(supplier)
    
        indexed_documents_total = len(indexed_documents)
        indexed_documents_scanned = len(indexed_documents)
    
        warnings = []
    
        if not indexed_documents:
            warnings.append(
                "No indexed documents were available as current supplier "
                "evidence."
            )

        if documents_without_chunks:
            warnings.append(
                f"{documents_without_chunks} indexed document(s) "
                "have no stored chunks and could not be inspected for "
                "supplier information."
            )
    
        if unreadable_documents:
            warnings.append(
                f"{len(unreadable_documents)} indexed document(s) "
                "could not be inspected because their chunk data was invalid."
            )
    
        if invalid_supplier_documents:
            warnings.append(
                f"{len(invalid_supplier_documents)} supplier document(s) "
                "were identified but failed evidence validation."
            )
    
        coverage = EvidenceCoverage(
            indexed_documents_total=indexed_documents_total,
            indexed_documents_scanned=indexed_documents_scanned,
            supplier_documents_identified=supplier_documents_identified,
            documents_without_chunks=documents_without_chunks,
            all_indexed_documents_scanned=(
                indexed_documents_scanned == indexed_documents_total
            ),
            invalid_supplier_documents=invalid_supplier_documents,
            unreadable_documents=unreadable_documents,
            warnings=warnings,
        )
    
        return suppliers, coverage
    
    def extract_supplier_evidence(self) -> list[SupplierEvidence]:
        """
        Backward-compatible convenience method for callers that only
        require the extracted supplier evidence.
        """
        suppliers, _ = self.extract_supplier_evidence_with_coverage()
        return suppliers
