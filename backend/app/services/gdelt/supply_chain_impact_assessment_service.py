
import re
from typing import Any

from app.services.gdelt.supply_chain_impact_models import (
    ASSESSMENT_COMPLETED,
    ASSESSMENT_FAILED,
    ASSESSMENT_SKIPPED,
    ASSESSMENT_VERSION,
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
    INVALID_EXTRACTION_DATA,
    CONTENT_QUALITY_NOT_ACCEPTABLE,
    ASSESSMENT_PROCESSING_ERROR,
    ImpactEvidence,
    SupplyChainImpactAssessment,
)


class SupplyChainImpactAssessmentService:

    RULE_VERSION = ASSESSMENT_VERSION

    # --------------------------------------------------------
    # Direct operational impact patterns
    # These patterns require an explicit operational consequence.
    # --------------------------------------------------------

    CONFIRMED_IMPACT_PATTERNS = {

        "PORT_DISRUPTION": [
            r"\bport\s+(?:operations?\s+)?(?:were\s+)?"
            r"(?:closed|suspended|halted|shut\s+down)\b",
            r"\bcargo\s+operations?\s+(?:were\s+)?"
            r"(?:suspended|halted|stopped)\b",
            r"\bcontainer\s+terminal\s+(?:was\s+)?"
            r"(?:closed|suspended|shut\s+down)\b",
            r"\bvessels?\s+(?:were\s+)?"
            r"(?:delayed|stranded|waiting\s+outside)\b",
            r"\bport\s+congestion\s+(?:caused|resulted\s+in)\b"
            r".{0,100}\b(?:delays?|disruption)\b",
        ],

        "TRANSPORT_DISRUPTION": [
            r"\b(?:freight|cargo|goods|shipments?)\s+"
            r"(?:movement|transportation|deliveries)\s+"
            r"(?:was|were)\s+(?:halted|suspended|stopped)\b",
            r"\b(?:railway|rail|road|highway)\s+"
            r"(?:was|were)\s+(?:closed|blocked|suspended)\b",
            r"\btransport(?:ation)?\s+"
            r"(?:was|were)\s+(?:halted|suspended|disrupted)\b",
            r"\bfreight\s+services?\s+(?:were\s+)?"
            r"(?:cancelled|suspended|halted)\b",
            r"\bshipments?\s+(?:were\s+)?"
            r"(?:delayed|cancelled|blocked)\b",
        ],

        "FACTORY_SHUTDOWN": [
            r"\bfactory\s+(?:was\s+)?"
            r"(?:shut\s+down|closed|suspended)\b",
            r"\bproduction\s+(?:was\s+)?"
            r"(?:halted|stopped|suspended)\b",
            r"\bmanufacturing\s+operations?\s+"
            r"(?:were\s+)?(?:halted|suspended|stopped)\b",
            r"\bplant\s+(?:was\s+)?"
            r"(?:shut\s+down|closed|suspended)\b",
        ],

        "TRADE_RESTRICTION": [
            r"\bexports?\s+(?:were\s+)?"
            r"(?:blocked|prohibited|suspended)\b",
            r"\bimports?\s+(?:were\s+)?"
            r"(?:blocked|prohibited|suspended)\b",
            r"\bshipments?\s+(?:were\s+)?"
            r"(?:blocked|stopped)\s+"
            r".{0,100}\b(?:export|import|trade)\b",
            r"\bexport\s+ban\s+(?:is|was|has\s+been)\s+"
            r"(?:in\s+force|implemented|enforced)\b",
            r"\bimport\s+restriction\s+(?:is|was|has\s+been)\s+"
            r"(?:implemented|enforced|in\s+force)\b",
        ],

        "ENERGY_DISRUPTION": [
            r"\bpower\s+(?:supply\s+)?"
            r"(?:was\s+)?(?:interrupted|cut\s+off|suspended)\b",
            r"\belectricity\s+supply\s+"
            r"(?:was\s+)?(?:interrupted|cut\s+off)\b",
            r"\bfuel\s+supplies?\s+(?:were\s+)?"
            r"(?:halted|suspended|cut\s+off)\b",
            r"\bpower\s+outage\s+"
            r".{0,100}\b(?:factory|plant|facility|production)\b",
        ],

        "COMMODITY_SHORTAGE": [
            r"\bshortage\s+of\s+(?:critical\s+)?"
            r"(?:raw\s+materials?|semiconductors?|"
            r"components?|commodities)\b",
            r"\b(?:raw\s+materials?|semiconductors?|"
            r"critical\s+materials?)\s+shortage\b",
            r"\bcommodity\s+shortage\b",
            r"\bsupply\s+of\s+.{1,60}\b"
            r"(?:ran\s+out|was\s+exhausted)\b",
        ],

        "INFRASTRUCTURE_DISRUPTION": [
            r"\b(?:bridge|tunnel|railway|highway)\s+"
            r"(?:was\s+)?(?:closed|destroyed|collapsed)\b"
            r".{0,100}\b(?:freight|cargo|transport|goods)\b",
            r"\b(?:freight|cargo|goods)\s+"
            r"(?:movement|transport)\s+"
            r"(?:was\s+)?(?:blocked|halted|disrupted)\b",
        ],
    }

    # --------------------------------------------------------
    # Potential impact patterns
    # These identify credible threats, not confirmed impacts.
    # --------------------------------------------------------

    POTENTIAL_IMPACT_PATTERNS = {

        "PORT_DISRUPTION": [
            r"\bport\s+(?:may|could|might)\s+"
            r"(?:close|shut\s+down|suspend)\b",
            r"\bport\s+workers?\s+(?:announced|planned)\s+"
            r"(?:a\s+)?strike\b",
        ],

        "TRANSPORT_DISRUPTION": [
            r"\btransport(?:ation)?\s+"
            r"(?:may|could|might)\s+be\s+disrupted\b",
            r"\bfreight\s+services?\s+"
            r"(?:may|could|might)\s+be\s+suspended\b",
        ],

        "FACTORY_SHUTDOWN": [
            r"\bfactory\s+(?:may|could|might)\s+close\b",
            r"\bproduction\s+(?:may|could|might)\s+"
            r"(?:stop|be\s+halted)\b",
        ],

        "TRADE_RESTRICTION": [
            r"\b(?:export|import)\s+ban\s+"
            r"(?:will|would|may|could)\s+"
            r"(?:take\s+effect|be\s+implemented)\b",
            r"\bproposed\s+(?:export|import)\s+restriction\b",
            r"\bannounced\s+(?:a\s+)?"
            r"(?:future\s+)?(?:export|import)\s+ban\b",
        ],

        "STRIKE": [
            r"\bworkers?\s+(?:announced|planned)\s+"
            r"(?:a\s+)?strike\b",
            r"\bstrike\s+(?:could|may|might)\s+"
            r"(?:disrupt|halt|affect)\b",
            r"\bstrike\s+threat\b",
        ],

        "NATURAL_DISASTER": [
            r"\bflooding\s+(?:threatens|could\s+affect|"
            r"may\s+affect)\s+"
            r"(?:factories|industrial\s+facilities|"
            r"transport|infrastructure)\b",
            r"\bstorm\s+(?:threatens|could\s+affect|"
            r"may\s+affect)\s+"
            r"(?:ports|factories|transport|infrastructure)\b",
        ],

        "ENERGY_DISRUPTION": [
            r"\bpower\s+shortage\s+"
            r"(?:could|may|might)\s+affect\b",
            r"\bfuel\s+shortage\s+"
            r"(?:could|may|might)\s+disrupt\b",
        ],

        "COMMODITY_SHORTAGE": [
            r"\bshortage\s+(?:could|may|might)\s+"
            r"affect\s+(?:production|manufacturing|supply)\b",
        ],
    }

    # --------------------------------------------------------
    # Explicit negative and resolved-event patterns
    # --------------------------------------------------------

    NEGATION_PATTERNS = [
        r"\bno\s+(?:reported\s+)?"
        r"(?:operational\s+)?disruption\b",
        r"\bno\s+(?:factory\s+closure|port\s+closure|"
        r"production\s+halt|transport\s+interruption)\b",
        r"\bnot\s+(?:closed|blocked|suspended|"
        r"disrupted|halted)\b",
        r"\b(?:did|does|will)\s+not\s+"
        r"(?:close|block|disrupt|halt)\b",
        r"\bavoided\s+(?:a\s+)?"
        r"(?:shutdown|closure|disruption)\b",
        r"\bprevented\s+(?:a\s+)?"
        r"(?:shutdown|closure|disruption)\b",
    ]

    RESOLVED_PATTERNS = [
        r"\boperations?\s+(?:have\s+)?resumed\b",
        r"\bproduction\s+(?:has\s+)?resumed\b",
        r"\bport\s+operations?\s+resumed\b",
        r"\bservices?\s+(?:have\s+)?resumed\b",
        r"\bdisruption\s+(?:has\s+)?ended\b",
        r"\bshutdown\s+(?:has\s+)?ended\b",
    ]

    CONTRADICTION_PATTERNS = [
        r"\bhowever\b",
        r"\balthough\b",
        r"\bdespite\b",
        r"\bbut\b",
        r"\bcontrary\s+to\b",
    ]

    # --------------------------------------------------------
    # Public assessment method
    # --------------------------------------------------------

    def assess_incident(
        self,
        article_text: str,
        incident: dict[str, Any],
        content_quality_status: str = "ACCEPTABLE",
    ) -> SupplyChainImpactAssessment:

        try:
            if content_quality_status != "ACCEPTABLE":
                return self._result(
                    outcome=EVENT_ONLY,
                    reason_codes=[CONTENT_QUALITY_NOT_ACCEPTABLE],
                    limitations=[
                        "Content quality is not acceptable for impact assessment."
                    ],
                    review_required=True,
                    confidence=None,
                )

            if not isinstance(article_text, str) or not article_text.strip():
                return self._failed_result(
                    INVALID_EXTRACTION_DATA,
                    "Original article text is missing or invalid.",
                )

            if not isinstance(incident, dict):
                return self._failed_result(
                    INVALID_EXTRACTION_DATA,
                    "Incident input must be a dictionary.",
                )

            incident_type = incident.get("incident_type")

            if not isinstance(incident_type, str) or not incident_type:
                return self._failed_result(
                    INVALID_EXTRACTION_DATA,
                    "Incident type is missing.",
                )

            source_evidence = self._get_source_evidence(
                article_text,
                incident,
            )

            if source_evidence is None:
                return self._failed_result(
                    INVALID_EXTRACTION_DATA,
                    "Original event evidence could not be validated.",
                )

            sentence = source_evidence["text"]
            start_offset = source_evidence["start_offset"]
            end_offset = source_evidence["end_offset"]

            normalized = sentence.casefold()

            event_evidence = ImpactEvidence(
                evidence_type=EVENT_EVIDENCE,
                text=sentence,
                start_offset=start_offset,
                end_offset=end_offset,
            )

            if self._contains_negation(normalized):
                return self._result(
                    outcome=EVENT_ONLY,
                    reason_codes=[NO_OPERATIONAL_IMPACT],
                    evidence=[event_evidence],
                    limitations=[
                        "The source sentence contains an explicit negative statement."
                    ],
                    review_required=False,
                    confidence=None,
                )

            confirmed_match = self._find_match(
                incident_type,
                normalized,
                self.CONFIRMED_IMPACT_PATTERNS,
            )

            potential_match = self._find_match(
                incident_type,
                normalized,
                self.POTENTIAL_IMPACT_PATTERNS,
            )

            if self._is_resolved(normalized):
                return self._result(
                    outcome=EVENT_ONLY,
                    reason_codes=[HISTORICAL_DISRUPTION_RESOLVED],
                    evidence=[event_evidence],
                    limitations=[
                        "The source describes a disruption that has already been resolved."
                    ],
                    review_required=False,
                    confidence=None,
                )

            if confirmed_match:
                matched_text = confirmed_match.group(0)
                operational_verb = re.search(
                    r"\b(?:was|were|is|are|has|have|had)\b",
                    matched_text,
                    re.IGNORECASE,
                )

                operational_end = (
                    confirmed_match.start() + operational_verb.start()
                    if operational_verb and operational_verb.start() > 0
                    else confirmed_match.end()
                )

                while (
                    operational_end > confirmed_match.start()
                    and sentence[operational_end - 1].isspace()
                ):
                    operational_end -= 1

                operational_evidence = self._make_evidence(
                    article_text,
                    start_offset,
                    sentence,
                    confirmed_match,
                    evidence_type=OPERATIONAL_EVIDENCE,
                    relative_end=operational_end,
                )

                impact_evidence = self._make_evidence(
                    article_text,
                    start_offset,
                    sentence,
                    confirmed_match,
                    evidence_type=IMPACT_EVIDENCE,
                )

                return self._result(
                    outcome=CONFIRMED_SUPPLY_CHAIN_IMPACT,
                    reason_codes=[
                        EXPLICIT_OPERATIONAL_DISRUPTION,
                        DIRECT_IMPACT_EVIDENCE,
                    ],
                    impact_categories=[
                        self._get_impact_category(incident_type)
                    ],
                    evidence=[
                        event_evidence,
                        operational_evidence,
                        impact_evidence,
                    ],
                    confidence=HIGH,
                    review_required=False,
                )

            if potential_match:
                potential_evidence = self._make_evidence(
                    article_text,
                    start_offset,
                    sentence,
                    potential_match,
                )

                return self._result(
                    outcome=POTENTIAL_SUPPLY_CHAIN_IMPACT,
                    reason_codes=[
                        CREDIBLE_OPERATIONAL_THREAT,
                        INCOMPLETE_IMPACT_EVIDENCE,
                    ],
                    impact_categories=[
                        self._get_impact_category(incident_type)
                    ],
                    evidence=[
                        event_evidence,
                        potential_evidence,
                    ],
                    limitations=[
                        "The article describes a credible operational threat, "
                        "but does not establish a completed disruption."
                    ],
                    confidence=MEDIUM,
                    review_required=True,
                )

            if incident_type == "STRIKE":
                return self._result(
                    outcome=POTENTIAL_SUPPLY_CHAIN_IMPACT,
                    reason_codes=[
                        CREDIBLE_OPERATIONAL_THREAT,
                        INCOMPLETE_IMPACT_EVIDENCE,
                    ],
                    evidence=[event_evidence],
                    limitations=[
                        "A strike is reported, but its operational consequences "
                        "are not established in the extracted sentence."
                    ],
                    confidence=LOW,
                    review_required=True,
                )

            return self._result(
                outcome=EVENT_ONLY,
                reason_codes=[
                    NO_SUPPLY_CHAIN_CONNECTION,
                    NO_OPERATIONAL_IMPACT,
                ],
                evidence=[event_evidence],
                limitations=[
                    "No explicit supply-chain operational impact was "
                    "identified in the extracted source sentence."
                ],
                confidence=None,
                review_required=False,
            )

        except Exception as exc:
            return self._failed_result(
                ASSESSMENT_PROCESSING_ERROR,
                f"Assessment processing failed: {type(exc).__name__}",
            )

    # --------------------------------------------------------
    # Source evidence validation
    # --------------------------------------------------------

    @staticmethod
    def _get_source_evidence(
        article_text: str,
        incident: dict[str, Any],
    ) -> dict[str, Any] | None:

        evidence_items = incident.get("evidence", [])

        if not isinstance(evidence_items, list):
            return None

        for item in evidence_items:
            if not isinstance(item, dict):
                continue

            if item.get("evidence_type") != "EVENT_DESCRIPTION":
                continue

            text = item.get("evidence_text")
            start = item.get("start_offset")
            end = item.get("end_offset")

            if not isinstance(text, str) or not text.strip():
                return None

            if (
                not isinstance(start, int)
                or isinstance(start, bool)
                or not isinstance(end, int)
                or isinstance(end, bool)
            ):
                return None

            if start < 0 or end <= start or end > len(article_text):
                return None

            source_text = article_text[start:end]

            if source_text != text:
                return None

            if incident.get("description") != text:
                return None

            return {
                "text": text,
                "start_offset": start,
                "end_offset": end,
            }

        return None

    # --------------------------------------------------------
    # Pattern matching
    # --------------------------------------------------------

    @staticmethod
    def _find_match(
        incident_type: str,
        text: str,
        pattern_groups: dict[str, list[str]],
    ) -> re.Match | None:

        patterns = pattern_groups.get(incident_type, [])

        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)

            if match:
                return match

        return None

    # --------------------------------------------------------
    # Evidence creation
    # --------------------------------------------------------

    @staticmethod
    def _make_evidence(
        article_text: str,
        sentence_start: int,
        sentence: str,
        match: re.Match,
        evidence_type: str = IMPACT_EVIDENCE,
        relative_end: int | None = None,
    ) -> ImpactEvidence:

        relative_start = match.start()
        relative_end = (
            relative_end
            if relative_end is not None
            else match.end()
        )

        absolute_start = sentence_start + relative_start
        absolute_end = sentence_start + relative_end

        evidence_text = article_text[
            absolute_start:absolute_end
        ]

        return ImpactEvidence(
            evidence_type=evidence_type,
            text=evidence_text,
            start_offset=absolute_start,
            end_offset=absolute_end,
        )

    # --------------------------------------------------------
    # Negation, resolution and category helpers
    # --------------------------------------------------------

    def _contains_negation(self, text: str) -> bool:
        return any(
            re.search(pattern, text, re.IGNORECASE)
            for pattern in self.NEGATION_PATTERNS
        )

    def _is_resolved(self, text: str) -> bool:
        return any(
            re.search(pattern, text, re.IGNORECASE)
            for pattern in self.RESOLVED_PATTERNS
        )

    @staticmethod
    def _get_impact_category(incident_type: str) -> str | None:

        mapping = {
            "PORT_DISRUPTION": "PORT_DISRUPTION",
            "TRANSPORT_DISRUPTION": "TRANSPORT_DISRUPTION",
            "FACTORY_SHUTDOWN": "PRODUCTION_DISRUPTION",
            "TRADE_RESTRICTION": "TRADE_RESTRICTION",
            "STRIKE": "LABOR_DISRUPTION",
            "NATURAL_DISASTER": "INFRASTRUCTURE_DISRUPTION",
            "ENERGY_DISRUPTION": "ENERGY_DISRUPTION",
            "COMMODITY_SHORTAGE": "COMMODITY_SHORTAGE",
        }

        return mapping.get(incident_type)

    # --------------------------------------------------------
    # Result construction
    # --------------------------------------------------------

    @staticmethod
    def _result(
        outcome: str,
        reason_codes: list[str],
        evidence: list[ImpactEvidence] | None = None,
        impact_categories: list[str] | None = None,
        limitations: list[str] | None = None,
        confidence: str | None = None,
        review_required: bool = False,
    ) -> SupplyChainImpactAssessment:

        return SupplyChainImpactAssessment(
            assessment_version=ASSESSMENT_VERSION,
            assessment_status=ASSESSMENT_COMPLETED,
            overall_outcome=outcome,
            qualifies_as_incident=(
                outcome == CONFIRMED_SUPPLY_CHAIN_IMPACT
            ),
            impact_categories=[
                category
                for category in (impact_categories or [])
                if category is not None
            ],
            confidence=confidence,
            reason_codes=reason_codes,
            evidence=evidence or [],
            limitations=limitations or [],
            review_required=review_required,
        )

    @staticmethod
    def _failed_result(
        reason_code: str,
        limitation: str,
    ) -> SupplyChainImpactAssessment:

        return SupplyChainImpactAssessment(
            assessment_version=ASSESSMENT_VERSION,
            assessment_status=ASSESSMENT_FAILED,
            overall_outcome=EVENT_ONLY,
            qualifies_as_incident=False,
            reason_codes=[reason_code],
            limitations=[limitation],
            confidence=None,
            review_required=True,
        )
