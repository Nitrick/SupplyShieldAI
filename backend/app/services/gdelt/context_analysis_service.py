
import re


class GdeltContextAnalysisService:
    RULE_VERSION = "GDELT-CONTEXT-2.0"

    SUPPLY_CHAIN_GROUPS = {
        "LOGISTICS": [
            "shipping", "freight", "logistics", "cargo",
            "port", "container", "vessel", "maritime",
            "supply route", "transport corridor",
        ],
        "MANUFACTURING": [
            "manufacturing", "factory", "production facility",
            "industrial production", "assembly plant",
        ],
        "TRADE": [
            "export restriction", "import restriction",
            "trade restriction", "export ban", "embargo",
            "tariff", "trade sanctions",
        ],
        "COMMODITIES": [
            "crude oil", "natural gas", "copper", "lithium",
            "semiconductor", "fertilizer", "grain", "wheat",
            "critical minerals", "raw materials",
        ],
        "SUPPLIERS": [
            "supplier", "supply chain", "shortage",
            "procurement", "inventory", "distribution network",
        ],
        "ENERGY": [
            "power grid", "energy supply", "fuel supply",
            "electricity shortage", "oil supply",
        ],
        "CLIMATE_AND_INFRASTRUCTURE": [
            "energy transition",
            "energy infrastructure",
            "critical infrastructure",
            "power infrastructure",
            "climate resilience",
            "infrastructure damage",
            "agricultural production",
            "food production",
            "water supply",
            "energy supply",
        ],

        "SUPPLY_CHAIN_IMPACT": [
            "operational disruption",
            "production capacity",
            "transport network",
            "distribution network",
            "raw material supply",
            "commodity supply",
            "industrial facility",
            "supply chain impact",
        ],
    }

    DISRUPTION_GROUPS = {
        "NATURAL_DISASTER": [
            "earthquake", "flood", "landslide", "wildfire",
            "hurricane", "cyclone", "drought",
        ],
        "TRANSPORT_DISRUPTION": [
            "port closure", "shipping disruption",
            "blocked shipping", "suspended shipping",
            "transport disruption", "closed railway",
        ],
        "PRODUCTION_DISRUPTION": [
            "factory shutdown", "production halted",
            "plant closure", "production disruption",
            "mine closure",
        ],
        "TRADE_DISRUPTION": [
            "export ban", "export restriction",
            "import ban", "trade embargo",
            "trade sanctions",
        ],
        "SHORTAGE": [
            "supply shortage", "shortage of",
            "stockout", "critical shortage",
            "supply disruption",
        ],
        "ENERGY_DISRUPTION": [
            "power outage", "fuel shortage",
            "energy crisis", "gas supply disruption",
        ],
        "CLIMATE_IMPACT": [
            "extreme weather",
            "climate disaster",
            "severe flooding",
            "agricultural losses",
            "crop failure",
            "infrastructure damage",
            "water scarcity",
        ],

        "OPERATIONAL_IMPACT": [
            "operations suspended",
            "operations disrupted",
            "production interrupted",
            "facility damaged",
            "transport halted",
            "supply chain disrupted",
        ],
    }

    EXCLUSION_PHRASES = [
        "drug trafficking",
        "narcotics trafficking",
        "cocaine trafficking",
        "methamphetamine trafficking",
        "fentanyl trafficking",
        "drug kingpin",
        "criminal organization",
        "school class size",
        "sports parade",
        "football parade",
    ]

    def __init__(
        self,
        repository,
        quality_assessment_service,
    ):
        self.repository = repository
        self.quality_assessment_service = quality_assessment_service

    @staticmethod
    def _find_evidence(text, groups):
        normalized = re.sub(r"\s+", " ", text.lower())
        evidence = []

        for category, phrases in groups.items():
            for phrase in phrases:
                pattern = re.compile(
                    r"(?<!\w)" + re.escape(phrase) + r"(?!\w)",
                    re.IGNORECASE,
                )

                match = pattern.search(normalized)

                if match:
                    start = max(0, match.start() - 100)
                    end = min(len(normalized), match.end() + 140)

                    evidence.append({
                        "category": category,
                        "phrase": phrase,
                        "snippet": normalized[start:end],
                    })

        return evidence

    def analyze_article(self, article):
        article_id = article["article_id"]
        title = article.get("title") or ""
        content = article.get("extracted_text") or ""
        text = f"{title}\n{content}"

        if len(content.strip()) < 200:
            return {
                "article_id": article_id,
                "context_status": "INSUFFICIENT_CONTEXT",
                "supply_chain_score": 0,
                "disruption_score": 0,
                "evidence": [],
                "reason": "Extracted content is too short for reliable context analysis.",
            }

        words = content.split()

        if len(words) < 50:
            return {
                "article_id": article_id,
                "context_status": "INSUFFICIENT_CONTEXT",
                "supply_chain_score": 0,
                "disruption_score": 0,
                "evidence": [],
                "reason": "Extracted content contains too few words.",
            }

        unique_word_ratio = (
            len(set(word.lower() for word in words)) / len(words)
        )

        if unique_word_ratio < 0.15:
            return {
                "article_id": article_id,
                "context_status": "INSUFFICIENT_CONTEXT",
                "supply_chain_score": 0,
                "disruption_score": 0,
                "evidence": [],
                "reason": "Extracted content appears repetitive or low quality.",
            }

        normalized_text = re.sub(r"\s+", " ", text.lower())

        exclusion_hits = [
            phrase
            for phrase in self.EXCLUSION_PHRASES
            if re.search(
                r"(?<!\w)" + re.escape(phrase) + r"(?!\w)",
                normalized_text,
            )
        ]

        supply_evidence = self._find_evidence(
            text, self.SUPPLY_CHAIN_GROUPS
        )

        disruption_evidence = self._find_evidence(
            text, self.DISRUPTION_GROUPS
        )

        supply_categories = {
            item["category"] for item in supply_evidence
        }

        disruption_categories = {
            item["category"] for item in disruption_evidence
        }

        # Count distinct evidence phrases rather than category matches.
        # A phrase appearing in multiple categories must contribute only once.
        supply_indicators = {
            item["phrase"].casefold().strip()
            for item in supply_evidence
        }

        supply_score = len(supply_indicators)
        disruption_score = len(disruption_categories)

        evidence = {
            "supply_chain": supply_evidence,
            "disruption": disruption_evidence,
            "exclusion_phrases": exclusion_hits,
        }

        # Criminal distribution and other out-of-scope topics
        # must not become supply-chain signals merely because
        # they contain words such as shipping or supplier.
        if exclusion_hits and not (
            supply_score >= 2 and disruption_score >= 1
        ):
            status = "NOT_SUPPLY_CHAIN_RELEVANT"
            reason = (
                "Content matched an out-of-scope topic. "
                "Commercial supply-chain relevance was not established."
            )

        elif supply_score >= 2 and disruption_score >= 1:
            status = "POTENTIAL_SUPPLY_CHAIN_RELEVANCE"
            reason = (
                "Multiple distinct supply-chain indicators and at least"
                "one disruption category were identified. "
            )

        elif supply_score >= 1 or disruption_score >= 1:
            status = "INSUFFICIENT_CONTEXT"
            reason = (
                "Relevant indicators were identified, but "
                "the evidence is insufficient to establish "
                "a supply-chain disruption."
            )

        else:
            status = "NOT_SUPPLY_CHAIN_RELEVANT"
            reason = (
                "No configured supply-chain or disruption "
                "indicators were identified."
            )

        return {
            "article_id": article_id,
            "context_status": status,
            "supply_chain_score": supply_score,
            "disruption_score": disruption_score,
            "evidence": evidence,
            "reason": reason,
        }

    def analyze_articles(self, article_ids):
        if not article_ids:
            raise ValueError("At least one article ID is required.")

        normalized_ids = []
        for article_id in article_ids:
            if (
                isinstance(article_id, bool)
                or not isinstance(article_id, int)
                or article_id < 1
            ):
                raise ValueError("Article IDs must be positive integers.")

            if article_id not in normalized_ids:
                normalized_ids.append(article_id)

        if len(normalized_ids) > 100:
            raise ValueError("A maximum of 100 article IDs is allowed.")

        quality_version = (
            self.quality_assessment_service.quality_service.RULE_VERSION
        )

        articles = self.repository.get_articles_by_ids(
            article_ids=normalized_ids,
            quality_version=quality_version,
        )

        found_ids = {article["article_id"] for article in articles}
        missing_ids = [
            article_id
            for article_id in normalized_ids
            if article_id not in found_ids
        ]

        if missing_ids:
            raise ValueError(
                "These articles are missing or do not have a current "
                "acceptable content-quality assessment: "
                + ", ".join(map(str, missing_ids))
            )

        assessments = [
            self.analyze_article(article)
            for article in articles
        ]

        saved = self.repository.save_assessments(
            assessments,
            quality_version=quality_version,
        )

        counts = {}
        for item in assessments:
            status = item["context_status"]
            counts[status] = counts.get(status, 0) + 1

        return {
            "rule_version": self.RULE_VERSION,
            "analysis_mode": "TARGETED",
            "quality_assessment": "REUSED_CURRENT_ACCEPTABLE_ASSESSMENTS",
            "requested_article_ids": normalized_ids,
            "articles_read": len(articles),
            "assessments_saved": saved,
            "by_status": counts,
        }

    def analyze_batch(self, limit=100):
        if limit < 1 or limit > 500:
            raise ValueError("Limit must be between 1 and 500.")

        quality_version = (
            self.quality_assessment_service.quality_service.RULE_VERSION
        )

        quality_batch = self.quality_assessment_service.assess_batch(
            limit=500
        )

        articles = self.repository.get_articles_for_analysis(
            limit=limit,
            quality_version=quality_version,
        )

        assessments = [
            self.analyze_article(article)
            for article in articles
        ]

        saved = self.repository.save_assessments(
            assessments,
            quality_version=quality_version,
        )

        counts = {}

        for item in assessments:
            status = item["context_status"]
            counts[status] = counts.get(status, 0) + 1

        return {
            "rule_version": self.RULE_VERSION,
            "quality_assessment": quality_batch,
            "articles_read": len(articles),
            "assessments_saved": saved,
            "by_status": counts,
        }
