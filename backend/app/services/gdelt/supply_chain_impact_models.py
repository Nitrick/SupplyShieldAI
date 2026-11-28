
from dataclasses import asdict, dataclass, field
from typing import Literal


# ============================================================
# Assessment Version
# ============================================================

ASSESSMENT_VERSION = "GDELT-SUPPLY-CHAIN-IMPACT-1.0"


# ============================================================
# Assessment Processing Status
# ============================================================

ASSESSMENT_COMPLETED = "COMPLETED"
ASSESSMENT_FAILED = "FAILED"
ASSESSMENT_SKIPPED = "SKIPPED"


AssessmentStatus = Literal[
    "COMPLETED",
    "FAILED",
    "SKIPPED",
]


# ============================================================
# Business Assessment Outcomes
# ============================================================

CONFIRMED_SUPPLY_CHAIN_IMPACT = (
    "CONFIRMED_SUPPLY_CHAIN_IMPACT"
)

POTENTIAL_SUPPLY_CHAIN_IMPACT = (
    "POTENTIAL_SUPPLY_CHAIN_IMPACT"
)

EVENT_ONLY = "EVENT_ONLY"


AssessmentOutcome = Literal[
    "CONFIRMED_SUPPLY_CHAIN_IMPACT",
    "POTENTIAL_SUPPLY_CHAIN_IMPACT",
    "EVENT_ONLY",
]


# ============================================================
# Supply Chain Impact Categories
# ============================================================

PRODUCTION_DISRUPTION = "PRODUCTION_DISRUPTION"
TRANSPORT_DISRUPTION = "TRANSPORT_DISRUPTION"
PORT_DISRUPTION = "PORT_DISRUPTION"
TRADE_RESTRICTION = "TRADE_RESTRICTION"
COMMODITY_SHORTAGE = "COMMODITY_SHORTAGE"
ENERGY_DISRUPTION = "ENERGY_DISRUPTION"
LABOR_DISRUPTION = "LABOR_DISRUPTION"
INFRASTRUCTURE_DISRUPTION = "INFRASTRUCTURE_DISRUPTION"


IMPACT_CATEGORIES = frozenset({
    PRODUCTION_DISRUPTION,
    TRANSPORT_DISRUPTION,
    PORT_DISRUPTION,
    TRADE_RESTRICTION,
    COMMODITY_SHORTAGE,
    ENERGY_DISRUPTION,
    LABOR_DISRUPTION,
    INFRASTRUCTURE_DISRUPTION,
})


# ============================================================
# Confidence Levels
# ============================================================

HIGH = "HIGH"
MEDIUM = "MEDIUM"
LOW = "LOW"


ConfidenceLevel = Literal[
    "HIGH",
    "MEDIUM",
    "LOW",
]


# ============================================================
# Evidence Types
# ============================================================

EVENT_EVIDENCE = "EVENT"
OPERATIONAL_EVIDENCE = "OPERATIONAL_IMPACT"
IMPACT_EVIDENCE = "IMPACT"
SOURCE_EVIDENCE = "SOURCE"


EvidenceType = Literal[
    "EVENT",
    "OPERATIONAL_IMPACT",
    "IMPACT",
    "SOURCE",
]


# ============================================================
# Assessment Reason Codes
# ============================================================

EXPLICIT_OPERATIONAL_DISRUPTION = (
    "EXPLICIT_OPERATIONAL_DISRUPTION"
)

DIRECT_IMPACT_EVIDENCE = "DIRECT_IMPACT_EVIDENCE"

CREDIBLE_OPERATIONAL_THREAT = (
    "CREDIBLE_OPERATIONAL_THREAT"
)

INCOMPLETE_IMPACT_EVIDENCE = (
    "INCOMPLETE_IMPACT_EVIDENCE"
)

AMBIGUOUS_OPERATIONAL_IMPACT = (
    "AMBIGUOUS_OPERATIONAL_IMPACT"
)

CONTRADICTORY_EVIDENCE = "CONTRADICTORY_EVIDENCE"

NO_SUPPLY_CHAIN_CONNECTION = (
    "NO_SUPPLY_CHAIN_CONNECTION"
)

NO_OPERATIONAL_IMPACT = "NO_OPERATIONAL_IMPACT"

HISTORICAL_DISRUPTION_RESOLVED = (
    "HISTORICAL_DISRUPTION_RESOLVED"
)

INVALID_EXTRACTION_DATA = "INVALID_EXTRACTION_DATA"

CONTENT_QUALITY_NOT_ACCEPTABLE = (
    "CONTENT_QUALITY_NOT_ACCEPTABLE"
)

ASSESSMENT_PROCESSING_ERROR = (
    "ASSESSMENT_PROCESSING_ERROR"
)


# ============================================================
# Evidence Model
# ============================================================

@dataclass
class ImpactEvidence:
    evidence_type: EvidenceType
    text: str
    start_offset: int | None = None
    end_offset: int | None = None


# ============================================================
# Assessment Result Model
# ============================================================

@dataclass
class SupplyChainImpactAssessment:
    assessment_version: str = ASSESSMENT_VERSION

    assessment_status: AssessmentStatus = ASSESSMENT_COMPLETED

    overall_outcome: AssessmentOutcome = EVENT_ONLY

    qualifies_as_incident: bool = False

    impact_categories: list[str] = field(default_factory=list)

    confidence: ConfidenceLevel | None = None

    reason_codes: list[str] = field(default_factory=list)

    evidence: list[ImpactEvidence] = field(default_factory=list)

    limitations: list[str] = field(default_factory=list)

    review_required: bool = False

    def to_dict(self) -> dict:
        """
        Convert the assessment into a JSON-serializable dictionary.
        """
        return asdict(self)


# ============================================================
# Assessment Validation Helpers
# ============================================================

def is_valid_impact_category(category: str) -> bool:
    return category in IMPACT_CATEGORIES


def is_confirmed_outcome(outcome: str) -> bool:
    return outcome == CONFIRMED_SUPPLY_CHAIN_IMPACT


def is_potential_outcome(outcome: str) -> bool:
    return outcome == POTENTIAL_SUPPLY_CHAIN_IMPACT


def qualifies_for_incident_persistence(
    assessment: SupplyChainImpactAssessment,
) -> bool:
    """
    Only a completed, confirmed assessment can qualify
    for incident persistence.
    """
    return (
        assessment.assessment_status == ASSESSMENT_COMPLETED
        and assessment.overall_outcome
        == CONFIRMED_SUPPLY_CHAIN_IMPACT
        and assessment.qualifies_as_incident
    )
