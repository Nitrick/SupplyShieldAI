
from typing import Any

from app.repositories.gdelt.classification_repository import (
    GdeltClassificationRepository,
)


class GdeltClassificationService:
    """
    Deterministic classification of GDELT events.

    These labels identify candidate signals for further investigation.
    They do not establish verified supply-chain disruptions.
    """

    RULE_VERSION = "GDELT-CLASSIFICATION-1.1"

    EVENT_RULES = {
        "143": {
            "category": "STRIKE_OR_BOYCOTT",
            "classification": "POTENTIAL_SIGNAL",
            "reason": (
                "Strike or boycott activity may interrupt production, "
                "transportation, or commercial operations."
            ),
        },
        "163": {
            "category": "EMBARGO_BOYCOTT_SANCTIONS",
            "classification": "POTENTIAL_SIGNAL",
            "reason": (
                "Embargo, boycott, or sanctions activity may restrict "
                "trade, suppliers, or access to materials."
            ),
        },
        "191": {
            "category": "BLOCKADE_OR_MOVEMENT_RESTRICTION",
            "classification": "POTENTIAL_SIGNAL",
            "reason": (
                "Blockade or movement restrictions may affect logistics "
                "routes and transportation."
            ),
        },
        "190": {
            "category": "CONVENTIONAL_MILITARY_FORCE",
            "classification": "NEEDS_REVIEW",
            "reason": (
                "Military activity may affect regional stability, "
                "infrastructure, or transportation, but operational "
                "supply-chain impact requires further evidence."
            ),
        },
        "171": {
            "category": "SEIZURE_OR_PROPERTY_DAMAGE",
            "classification": "NEEDS_REVIEW",
            "reason": (
                "Property seizure or damage may affect facilities "
                "or infrastructure; supply-chain relevance is unconfirmed."
            ),
        },
        "144": {
            "category": "OBSTRUCTION_OF_PASSAGE",
            "classification": "NEEDS_REVIEW",
            "reason": (
                "Obstruction of passage may affect transportation, "
                "but the affected route and operational impact need review."
            ),
        },
        "172": {
            "category": "ADMINISTRATIVE_SANCTIONS",
            "classification": "NEEDS_REVIEW",
            "reason": (
                "Administrative sanctions may have commercial implications, "
                "but their relevance to supply-chain operations is unclear."
            ),
        },
    }

    def __init__(
        self,
        repository: GdeltClassificationRepository,
    ):
        self.repository = repository


    def classify_event(self, event: dict[str, Any]) -> dict[str, Any]:
        event_code = str(event.get("event_code") or "").strip()

        base_event_code = (
            event_code[:3] if len(event_code) >= 3 else event_code
        )

        rule = self.EVENT_RULES.get(base_event_code)

        if rule is None:
            category = "OUTSIDE_INITIAL_DISRUPTION_SCOPE"
            classification = "IRRELEVANT"
            reason = (
                "Event code is not included in the current "
                "supply-chain disruption classification rules."
            )
        else:
            category = rule["category"]
            classification = rule["classification"]
            reason = rule["reason"]

        return {
            "event_id": event["event_id"],
            "event_code": event_code,
            "category": category,
            "classification": classification,
            "reason": reason,
            "rule_version": self.RULE_VERSION,
        }

    def classify_all_events(self) -> dict[str, Any]:
        events = self.repository.get_events_for_classification()

        classifications = [
            self.classify_event(event)
            for event in events
        ]

        saved_count = self.repository.save_classifications(
            classifications
        )

        return {
            "rule_version": self.RULE_VERSION,
            "total_events_read": len(events),
            "classifications_saved": saved_count,
            "summary": self.repository.get_classification_summary(),
        }
