
"""
Deterministic qualification policy for supply-chain impact assessment.

Policy: Evidence-first qualification.

An event can only be confirmed when the source article provides
explicit evidence of an affected supply-chain operation and its impact.
"""

from app.services.gdelt.supply_chain_impact_models import (
    CONFIRMED_SUPPLY_CHAIN_IMPACT,
    POTENTIAL_SUPPLY_CHAIN_IMPACT,
    EVENT_ONLY,
    HIGH,
    MEDIUM,
    LOW,
    EVENT_EVIDENCE,
    OPERATIONAL_EVIDENCE,
    IMPACT_EVIDENCE,
    EXPLICIT_OPERATIONAL_DISRUPTION,
    DIRECT_IMPACT_EVIDENCE,
    CREDIBLE_OPERATIONAL_THREAT,
    INCOMPLETE_IMPACT_EVIDENCE,
    AMBIGUOUS_OPERATIONAL_IMPACT,
    CONTRADICTORY_EVIDENCE,
    NO_SUPPLY_CHAIN_CONNECTION,
    NO_OPERATIONAL_IMPACT,
    HISTORICAL_DISRUPTION_RESOLVED,
)


# ============================================================
# Evidence-first qualification policy
# ============================================================

REQUIRED_CONFIRMED_EVIDENCE = frozenset({
    EVENT_EVIDENCE,
    OPERATIONAL_EVIDENCE,
    IMPACT_EVIDENCE,
})


# ============================================================
# Outcome decision rules
# ============================================================

CONFIRMED_OUTCOME_RULES = frozenset({
    EXPLICIT_OPERATIONAL_DISRUPTION,
    DIRECT_IMPACT_EVIDENCE,
})

POTENTIAL_OUTCOME_RULES = frozenset({
    CREDIBLE_OPERATIONAL_THREAT,
    INCOMPLETE_IMPACT_EVIDENCE,
    AMBIGUOUS_OPERATIONAL_IMPACT,
    CONTRADICTORY_EVIDENCE,
})

EVENT_ONLY_RULES = frozenset({
    NO_SUPPLY_CHAIN_CONNECTION,
    NO_OPERATIONAL_IMPACT,
})


# ============================================================
# Confidence policy
# ============================================================

OUTCOME_CONFIDENCE = {
    CONFIRMED_SUPPLY_CHAIN_IMPACT: HIGH,
    POTENTIAL_SUPPLY_CHAIN_IMPACT: MEDIUM,
    EVENT_ONLY: None,
}

# Weak or ambiguous evidence must never be promoted to confirmed.
WEAK_EVIDENCE_CONFIDENCE = LOW


# ============================================================
# Historical event policy
# ============================================================

HISTORICAL_EVENT_REASON_CODES = frozenset({
    HISTORICAL_DISRUPTION_RESOLVED,
})


# ============================================================
# Persistence policy
# ============================================================

PERSISTABLE_OUTCOMES = frozenset({
    CONFIRMED_SUPPLY_CHAIN_IMPACT,
})


def get_required_evidence_types() -> frozenset[str]:
    """Evidence types required for a confirmed impact."""
    return REQUIRED_CONFIRMED_EVIDENCE


def get_confidence_for_outcome(outcome: str) -> str | None:
    """Return the default confidence associated with an outcome."""
    return OUTCOME_CONFIDENCE.get(outcome)


def can_persist_outcome(outcome: str) -> bool:
    """Only confirmed supply-chain impacts are persistable."""
    return outcome in PERSISTABLE_OUTCOMES
