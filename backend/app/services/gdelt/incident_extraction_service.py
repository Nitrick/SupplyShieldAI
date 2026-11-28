
import re
from typing import Any

from datetime import datetime


class GdeltIncidentExtractionService:

    RULE_VERSION = "GDELT-INCIDENT-1.3"

    INCIDENT_RULES = {
        "PORT_DISRUPTION": [
            r"\bport\s+(?:was\s+)?closed\b",
            r"\bport\s+operations?\s+(?:were\s+)?suspended\b",
            r"\bport\s+closure\b",
            r"\bport\s+shut\s+down\b",
            r"\bcargo\s+operations?\s+(?:were\s+)?suspended\b",
        ],
        "TRANSPORT_DISRUPTION": [
            r"\bshipping\s+route\s+(?:was\s+)?blocked\b",
            r"\bshipping\s+disruption\b",
            r"\brailway\s+(?:was\s+)?closed\b",
            r"\broad\s+(?:was\s+)?closed\b",
            r"\btransport(?:ation)?\s+(?:was\s+)?disrupted\b",
            r"\btraffic\s+(?:was\s+)?halted\b",
        ],
        "FACTORY_SHUTDOWN": [
            r"\bfactory\s+(?:was\s+)?shut\s+down\b",
            r"\bfactory\s+closed\b",
            r"\bproduction\s+(?:was\s+)?halted\b",
            r"\bplant\s+(?:was\s+)?shut\s+down\b",
            r"\bmanufacturing\s+operations?\s+(?:were\s+)?suspended\b",
        ],
        "TRADE_RESTRICTION": [
            r"\bexport\s+ban\b",
            r"\bimports?\s+(?:were\s+)?banned\b",
            r"\bimport\s+restriction\b",
            r"\bexport\s+restriction\b",
            r"\btrade\s+embargo\b",
        ],
        "STRIKE": [
            r"\bport\s+workers?\s+(?:went\s+on\s+)?strike\b",
            r"\btransport\s+workers?\s+(?:went\s+on\s+)?strike\b",
            r"\bworkers?\s+went\s+on\s+strike\b",
            r"\blabor\s+strike\b",
            r"\blabour\s+strike\b",
        ],
        "NATURAL_DISASTER": [
            r"\bearthquake\b",
            r"\bsevere\s+flood(?:ing)?\b",
            r"\bcyclone\b",
            r"\bhurricane\b",
            r"\blandslide\b",
        ],
        "ENERGY_DISRUPTION": [
            r"\bpower\s+outage\b",
            r"\belectricity\s+outage\b",
            r"\bfuel\s+shortage\b",
            r"\bgas\s+supply\s+disruption\b",
            r"\bpower\s+supply\s+(?:was\s+)?interrupted\b",
        ],
        "COMMODITY_SHORTAGE": [
            r"\bshortage\s+of\s+semiconductors\b",
            r"\bshortage\s+of\s+raw\s+materials\b",
            r"\braw\s+material\s+shortage\b",
            r"\bcommodity\s+shortage\b",
            r"\bcritical\s+material\s+shortage\b",
        ],
    }

    OPERATIONAL_IMPACTS = {
        "PORT_DISRUPTION": "CARGO_MOVEMENT_INTERRUPTED",
        "TRANSPORT_DISRUPTION": "TRANSPORT_MOVEMENT_INTERRUPTED",
        "FACTORY_SHUTDOWN": "PRODUCTION_INTERRUPTED",
        "TRADE_RESTRICTION": "TRADE_RESTRICTED",
        "STRIKE": "LABOUR_ACTIVITY_DISRUPTION",
        "NATURAL_DISASTER": "POTENTIAL_PHYSICAL_INFRASTRUCTURE_IMPACT",
        "ENERGY_DISRUPTION": "ENERGY_SUPPLY_INTERRUPTED",
        "COMMODITY_SHORTAGE": "COMMODITY_AVAILABILITY_REDUCED",
    }

    NEGATION_PATTERNS = [
        r"\bno\s+(?:reported\s+)?(?:port\s+)?disruption\b",
        r"\bno\b.{0,180}\b(?:factory\s+closure|port\s+disruption|"
        r"transportation?\s+interruption|trade\s+restriction|"
        r"commodity\s+shortage|production\s+halt|factory\s+shutdown)\b"
        r".{0,100}\b(?:reported|identified|confirmed|occurred|exists?)\b",
        r"\bnot\s+(?:closed|blocked|suspended|disrupted|halted)\b",
        r"\b(?:did|does|will)\s+not\s+(?:close|block|disrupt|halt)\b",
        r"\bavoided\s+(?:a\s+)?(?:shutdown|closure|disruption)\b",
        r"\bprevented\s+(?:a\s+)?(?:shutdown|closure|disruption)\b",
        r"\b(?:operations|production|services)\s+resumed\b",
        r"\b(?:does|do|did)\s+not\s+(?:report|mention|describe|identify)"
        r"\b.{0,120}\b(?:disruption|shutdown|closure|shortage|restriction)\b",
    ]

    # A deliberately limited, explicit location dictionary.
    # These entries are not a complete geographic database.
    #
    # Format:
    # alias: (normalized location name, country)
    #
    # City/port mentions are more specific than country mentions.

    LOCATION_ALIASES = {
        "port of singapore": ("Port of Singapore", "Singapore"),
        "singapore": ("Singapore", "Singapore"),
        "port of shanghai": ("Port of Shanghai", "China"),
        "shanghai": ("Shanghai", "China"),
        "shenzhen": ("Shenzhen", "China"),
        "ningbo": ("Ningbo", "China"),
        "qingdao": ("Qingdao", "China"),
        "tianjin": ("Tianjin", "China"),
        "guangzhou": ("Guangzhou", "China"),
        "hong kong": ("Hong Kong", "China"),
        "busan": ("Busan", "South Korea"),
        "tokyo": ("Tokyo", "Japan"),
        "yokohama": ("Yokohama", "Japan"),
        "mumbai": ("Mumbai", "India"),
        "mundra": ("Mundra", "India"),
        "chennai": ("Chennai", "India"),
        "nhava sheva": ("Nhava Sheva", "India"),
        "jnpt": ("JNPT", "India"),
        "colombo": ("Colombo", "Sri Lanka"),
        "karachi": ("Karachi", "Pakistan"),
        "jebel ali": ("Jebel Ali", "United Arab Emirates"),
        "dubai": ("Dubai", "United Arab Emirates"),
        "rotterdam": ("Rotterdam", "Netherlands"),
        "antwerp": ("Antwerp", "Belgium"),
        "hamburg": ("Hamburg", "Germany"),
        "felixstowe": ("Felixstowe", "United Kingdom"),
        "suez canal": ("Suez Canal", "Egypt"),
        "port said": ("Port Said", "Egypt"),
        "alexandria": ("Alexandria", "Egypt"),
        "los angeles": ("Los Angeles", "United States"),
        "long beach": ("Long Beach", "United States"),
        "new york": ("New York", "United States"),
        "houston": ("Houston", "United States"),
        "seattle": ("Seattle", "United States"),
        "vancouver": ("Vancouver", "Canada"),
        "montreal": ("Montreal", "Canada"),
        "santos": ("Santos", "Brazil"),
        "durban": ("Durban", "South Africa"),
        "mombasa": ("Mombasa", "Kenya"),
        "lagos": ("Lagos", "Nigeria"),
        "istanbul": ("Istanbul", "Turkey"),
        "piraeus": ("Piraeus", "Greece"),
        "odesa": ("Odesa", "Ukraine"),
        "odessa": ("Odesa", "Ukraine"),
        "kyiv": ("Kyiv", "Ukraine"),
        "moscow": ("Moscow", "Russia"),
    }

    COUNTRY_ALIASES = {
        "united states": "United States",
        "usa": "United States",
        "u.s.a.": "United States",
        "u.s.": "United States",
        "america": "United States",
        "united kingdom": "United Kingdom",
        "uk": "United Kingdom",
        "u.k.": "United Kingdom",
        "britain": "United Kingdom",
        "great britain": "United Kingdom",
        "south korea": "South Korea",
        "north korea": "North Korea",
        "uae": "United Arab Emirates",
        "u.a.e.": "United Arab Emirates",
        "russia": "Russia",
        "ukraine": "Ukraine",
        "india": "India",
        "china": "China",
        "japan": "Japan",
        "germany": "Germany",
        "france": "France",
        "italy": "Italy",
        "spain": "Spain",
        "netherlands": "Netherlands",
        "belgium": "Belgium",
        "turkey": "Turkey",
        "türkiye": "Turkey",
        "iran": "Iran",
        "iraq": "Iraq",
        "israel": "Israel",
        "saudi arabia": "Saudi Arabia",
        "egypt": "Egypt",
        "south africa": "South Africa",
        "nigeria": "Nigeria",
        "kenya": "Kenya",
        "pakistan": "Pakistan",
        "bangladesh": "Bangladesh",
        "sri lanka": "Sri Lanka",
        "nepal": "Nepal",
        "myanmar": "Myanmar",
        "thailand": "Thailand",
        "vietnam": "Vietnam",
        "indonesia": "Indonesia",
        "malaysia": "Malaysia",
        "philippines": "Philippines",
        "singapore": "Singapore",
        "australia": "Australia",
        "new zealand": "New Zealand",
        "canada": "Canada",
        "mexico": "Mexico",
        "brazil": "Brazil",
        "argentina": "Argentina",
        "chile": "Chile",
        "colombia": "Colombia",
        "peru": "Peru",
        "poland": "Poland",
        "sweden": "Sweden",
        "norway": "Norway",
        "denmark": "Denmark",
        "finland": "Finland",
        "greece": "Greece",
        "portugal": "Portugal",
        "switzerland": "Switzerland",
        "austria": "Austria",
        "ireland": "Ireland",
    }

    # Explicit organization aliases. This is intentionally not
    # an attempt to recognize every company in the world.
    ORGANIZATION_ALIASES = {
        "maersk": "Maersk",
        "msc": "MSC",
        "cma cgm": "CMA CGM",
        "hapag-lloyd": "Hapag-Lloyd",
        "cosco": "COSCO",
        "evergreen": "Evergreen",
        "samsung": "Samsung",
        "toyota": "Toyota",
        "volkswagen": "Volkswagen",
        "tata steel": "Tata Steel",
        "arcelormittal": "ArcelorMittal",
        "intel": "Intel",
        "tsmc": "TSMC",
        "apple": "Apple",
        "boeing": "Boeing",
        "airbus": "Airbus",
        "shell": "Shell",
        "bp": "BP",
        "exxonmobil": "ExxonMobil",
        "chevron": "Chevron",
    }

    LOGISTICS_OPERATOR_ALIASES = {
        "maersk": "Maersk",
        "msc": "MSC",
        "cma cgm": "CMA CGM",
        "hapag-lloyd": "Hapag-Lloyd",
        "cosco": "COSCO",
        "evergreen": "Evergreen",
    }

    INFRASTRUCTURE_ALIASES = {
        "suez canal": "Suez Canal",
        "panama canal": "Panama Canal",
        "strait of hormuz": "Strait of Hormuz",
        "bab el-mandeb": "Bab el-Mandeb",
        "port of singapore": "Port of Singapore",
        "port of shanghai": "Port of Shanghai",
        "port of rotterdam": "Port of Rotterdam",
        "port of los angeles": "Port of Los Angeles",
        "port of long beach": "Port of Long Beach",
        "port of hamburg": "Port of Hamburg",
        "port of antwerp": "Port of Antwerp",
        "port of mumbai": "Port of Mumbai",
        "port of chennai": "Port of Chennai",
        "port of mundra": "Port of Mundra",
    }

    COMMODITY_ALIASES = {
        "crude oil": "Crude Oil",
        "natural gas": "Natural Gas",
        "liquefied natural gas": "Liquefied Natural Gas",
        "lng": "Liquefied Natural Gas",
        "coal": "Coal",
        "wheat": "Wheat",
        "rice": "Rice",
        "corn": "Corn",
        "maize": "Corn",
        "soybeans": "Soybeans",
        "copper": "Copper",
        "aluminium": "Aluminium",
        "aluminum": "Aluminium",
        "steel": "Steel",
        "iron ore": "Iron Ore",
        "lithium": "Lithium",
        "cobalt": "Cobalt",
        "nickel": "Nickel",
        "copper concentrate": "Copper Concentrate",
        "semiconductors": "Semiconductors",
        "semiconductor": "Semiconductors",
        "computer chips": "Semiconductors",
        "microchips": "Semiconductors",
        "fertilizer": "Fertilizer",
        "fertiliser": "Fertilizer",
        "urea": "Urea",
        "phosphate": "Phosphate",
        "palm oil": "Palm Oil",
        "cotton": "Cotton",
        "rubber": "Rubber",
        "sugar": "Sugar",
        "coffee": "Coffee",
        "cocoa": "Cocoa",
    }

    @staticmethod
    def _compile_alias_pattern(alias: str):
        escaped = re.escape(alias)
        return re.compile(
            rf"(?<!\w){escaped}(?!\w)",
            re.IGNORECASE,
        )

    def _find_location_mentions(
        self,
        sentence: str,
        sentence_start: int,
    ) -> list[dict[str, Any]]:

        matches = []

        # Find specific cities and ports first.
        for alias, (location, country) in self.LOCATION_ALIASES.items():
            pattern = self._compile_alias_pattern(alias)

            for match in pattern.finditer(sentence):
                matches.append({
                    "kind": "PLACE",
                    "name": location,
                    "country": country,
                    "start_offset": sentence_start + match.start(),
                    "end_offset": sentence_start + match.end(),
                    "evidence_text": match.group(),
                })

        # Find country mentions.
        for alias, country in self.COUNTRY_ALIASES.items():
            pattern = self._compile_alias_pattern(alias)

            for match in pattern.finditer(sentence):
                matches.append({
                    "kind": "COUNTRY",
                    "name": country,
                    "country": country,
                    "start_offset": sentence_start + match.start(),
                    "end_offset": sentence_start + match.end(),
                    "evidence_text": match.group(),
                })

        # Remove overlapping matches, preferring the longest match.
        matches.sort(
            key=lambda item: (
                item["start_offset"],
                -(item["end_offset"] - item["start_offset"]),
            )
        )

        selected = []

        for candidate in matches:
            overlaps = any(
                candidate["start_offset"] < existing["end_offset"]
                and candidate["end_offset"] > existing["start_offset"]
                for existing in selected
            )

            if not overlaps:
                selected.append(candidate)

        return selected

    def _extract_location(
        self,
        sentence: str,
        sentence_start: int,
    ) -> dict[str, Any]:

        mentions = self._find_location_mentions(
            sentence,
            sentence_start,
        )

        if not mentions:
            return {
                "event_location": None,
                "event_country": None,
                "evidence": [],
            }

        specific_places = [
            item for item in mentions
            if item["kind"] == "PLACE"
        ]

        first_country = next(
            (
                item["country"]
                for item in mentions
                if item["kind"] == "COUNTRY"
            ),
            None,
        )

        # Prefer a specific city or port over a country-only mention.
        selected_place = specific_places[0] if specific_places else None

        event_location = (
            selected_place["name"]
            if selected_place
            else None
        )

        event_country = (
            selected_place["country"]
            if selected_place
            else first_country
        )

        location_evidence = [
            {
                "evidence_type": "LOCATION_MENTION",
                "evidence_text": item["evidence_text"],
                "start_offset": item["start_offset"],
                "end_offset": item["end_offset"],
            }
            for item in mentions
        ]

        return {
            "event_location": event_location,
            "event_country": event_country,
            "evidence": location_evidence,
        }

    MONTH_PATTERN = (
        r"January|February|March|April|May|June|July|August|"
        r"September|October|November|December"
    )

    DATE_PATTERNS = [
        # ISO: 2026-11-14
        (
            re.compile(
                r"\b\d{4}-\d{2}-\d{2}\b"
            ),
            ["%Y-%m-%d"],
        ),

        # November 14, 2026
        (
            re.compile(
                rf"\b(?:{MONTH_PATTERN})\s+"
                r"\d{1,2}(?:st|nd|rd|th)?[,]?\s+\d{4}\b",
                re.IGNORECASE,
            ),
            [
                "%B %d, %Y",
                "%B %d %Y",
            ],
        ),

        # 14 November 2026
        (
            re.compile(
                rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s+"
                rf"(?:{MONTH_PATTERN})\s+\d{{4}}\b",
                re.IGNORECASE,
            ),
            [
                "%d %B %Y",
            ],
        ),

        # Nov 14, 2026
        (
            re.compile(
                r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|"
                r"Sept|Oct|Nov|Dec)[a-z]*\s+"
                r"\d{1,2}(?:st|nd|rd|th)?[,]?\s+\d{4}\b",
                re.IGNORECASE,
            ),
            [
                "%b %d, %Y",
                "%b %d %Y",
                "%B %d, %Y",
                "%B %d %Y",
            ],
        ),
    ]

    @staticmethod
    def _remove_ordinal_suffix(value: str) -> str:
        return re.sub(
            r"(\d)(st|nd|rd|th)\b",
            r"\1",
            value,
            flags=re.IGNORECASE,
        )

    @classmethod
    def _parse_date_text(cls, value: str) -> str | None:
        normalized = cls._remove_ordinal_suffix(value.strip())

        for fmt in (
            "%Y-%m-%d",
            "%B %d, %Y",
            "%B %d %Y",
            "%b %d, %Y",
            "%b %d %Y",
            "%d %B %Y",
        ):
            try:
                return datetime.strptime(
                    normalized,
                    fmt,
                ).date().isoformat()
            except ValueError:
                continue

        return None

    @classmethod
    def _extract_date_mentions(
        cls,
        sentence: str,
        sentence_start: int,
    ) -> list[dict[str, Any]]:

        mentions = []

        for pattern, _formats in cls.DATE_PATTERNS:
            for match in pattern.finditer(sentence):
                parsed_date = cls._parse_date_text(match.group())

                if parsed_date is None:
                    continue

                mentions.append({
                    "date": parsed_date,
                    "start_offset": sentence_start + match.start(),
                    "end_offset": sentence_start + match.end(),
                    "evidence_text": match.group(),
                    "local_start": match.start(),
                    "local_end": match.end(),
                })

        # Remove duplicate/overlapping date matches.
        mentions.sort(
            key=lambda item: (
                item["local_start"],
                -(item["local_end"] - item["local_start"]),
            )
        )

        selected = []

        for candidate in mentions:
            overlaps = any(
                candidate["local_start"] < existing["local_end"]
                and candidate["local_end"] > existing["local_start"]
                for existing in selected
            )

            if not overlaps:
                selected.append(candidate)

        return selected

    @classmethod
    def _extract_event_dates(
        cls,
        sentence: str,
        sentence_start: int,
    ) -> dict[str, Any]:

        mentions = cls._extract_date_mentions(
            sentence,
            sentence_start,
        )

        if not mentions:
            return {
                "event_start_date": None,
                "event_end_date": None,
                "evidence": [],
            }

        start_date = mentions[0]["date"]
        end_date = None

        # Only interpret two dates as a range when explicit
        # range language connects them.
        if len(mentions) >= 2:
            first = mentions[0]
            second = mentions[1]

            between_text = sentence[
                first["local_end"]:second["local_start"]
            ].lower()

            before_first = sentence[
                max(0, first["local_start"] - 30):
                first["local_start"]
            ].lower()

            explicit_range = (
                re.search(r"\bfrom\s*$", before_first)
                and re.search(r"\bto\b|\bthrough\b|\buntil\b", between_text)
            ) or (
                re.search(r"\bbetween\s*$", before_first)
                and re.search(r"\band\b", between_text)
            )

            if explicit_range:
                end_date = second["date"]

        evidence = [
            {
                "evidence_type": "EVENT_DATE",
                "evidence_text": item["evidence_text"],
                "start_offset": item["start_offset"],
                "end_offset": item["end_offset"],
            }
            for item in mentions[:2]
            if (
                item["date"] == start_date
                or item["date"] == end_date
            )
        ]

        return {
            "event_start_date": start_date,
            "event_end_date": end_date,
            "evidence": evidence,
        }

    def _find_dictionary_mentions(
        self,
        sentence: str,
        sentence_start: int,
        aliases: dict[str, str],
        entity_type: str,
    ) -> list[dict[str, Any]]:
        """
        Find explicit dictionary matches and preserve exact
        source offsets. Longer overlapping aliases take priority.
        """
        matches = []

        for alias, normalized_name in aliases.items():
            pattern = self._compile_alias_pattern(alias)

            for match in pattern.finditer(sentence):
                matches.append({
                    "entity_type": entity_type,
                    "entity_name": match.group(),
                    "normalized_name": normalized_name,
                    "start_offset": sentence_start + match.start(),
                    "end_offset": sentence_start + match.end(),
                    "evidence_text": match.group(),
                    "local_start": match.start(),
                    "local_end": match.end(),
                })

        # Prefer longer matches when aliases overlap.
        matches.sort(
            key=lambda item: (
                item["local_start"],
                -(item["local_end"] - item["local_start"]),
            )
        )

        selected = []

        for candidate in matches:
            overlaps = any(
                candidate["local_start"] < existing["local_end"]
                and candidate["local_end"] > existing["local_start"]
                for existing in selected
            )

            if not overlaps:
                selected.append(candidate)

        return selected

    def _extract_entities(
        self,
        sentence: str,
        sentence_start: int,
    ) -> dict[str, Any]:

        dictionaries = [
            (self.ORGANIZATION_ALIASES, "ORGANIZATION"),
            (
                self.LOGISTICS_OPERATOR_ALIASES,
                "LOGISTICS_OPERATOR",
            ),
            (
                self.INFRASTRUCTURE_ALIASES,
                "INFRASTRUCTURE",
            ),
        ]

        all_mentions = []

        for aliases, entity_type in dictionaries:
            all_mentions.extend(
                self._find_dictionary_mentions(
                    sentence,
                    sentence_start,
                    aliases,
                    entity_type,
                )
            )

        # An operator may also be an organization.
        # Prefer the more specific logistics classification.
        all_mentions.sort(
            key=lambda item: (
                item["start_offset"],
                item["entity_type"] != "LOGISTICS_OPERATOR",
            )
        )

        # If the same text span is classified as both an
        # organization and a logistics operator, retain the
        # more specific logistics classification.
        selected_mentions = []
        seen_spans = set()

        for mention in all_mentions:
            span = (
                mention["start_offset"],
                mention["end_offset"],
            )

            if span in seen_spans:
                continue

            seen_spans.add(span)
            selected_mentions.append(mention)

        unique_entities = {}
        evidence = []

        for mention in selected_mentions:
            key = (
                mention["entity_type"],
                mention["normalized_name"].casefold(),
            )

            if key not in unique_entities:
                unique_entities[key] = {
                    "entity_type": mention["entity_type"],
                    "entity_name": mention["normalized_name"],
                    "normalized_name": mention["normalized_name"].casefold(),
                }

            evidence.append({
                "evidence_type": (
                    f"{mention['entity_type']}_MENTION"
                ),
                "evidence_text": mention["evidence_text"],
                "start_offset": mention["start_offset"],
                "end_offset": mention["end_offset"],
            })

        return {
            "entities": list(unique_entities.values()),
            "evidence": evidence,
        }

    def _extract_commodities(
        self,
        sentence: str,
        sentence_start: int,
    ) -> dict[str, Any]:

        mentions = self._find_dictionary_mentions(
            sentence,
            sentence_start,
            self.COMMODITY_ALIASES,
            "COMMODITY",
        )

        unique_commodities = {}
        evidence = []

        for mention in mentions:
            normalized_name = mention["normalized_name"]

            key = normalized_name.casefold()

            if key not in unique_commodities:
                unique_commodities[key] = {
                    "commodity_name": normalized_name,
                    "normalized_name": key,
                }

            evidence.append({
                "evidence_type": "COMMODITY_MENTION",
                "evidence_text": mention["evidence_text"],
                "start_offset": mention["start_offset"],
                "end_offset": mention["end_offset"],
            })

        return {
            "commodities": list(unique_commodities.values()),
            "evidence": evidence,
        }

    def extract(
        self,
        title: str | None,
        article_text: str,
    ) -> dict[str, Any]:

        if not article_text or not article_text.strip():
            return {
                "status": "INSUFFICIENT_CONTENT",
                "incidents": [],
                "rule_version": self.RULE_VERSION,
            }

        incidents = []
        seen = set()

        for sentence, start, end in self._sentences(article_text):

            normalized = re.sub(
                r"\s+",
                " ",
                sentence.lower(),
            ).strip()

            if self._is_negated(normalized):
                continue

            for incident_type, patterns in self.INCIDENT_RULES.items():

                matched_pattern = next(
                    (
                        pattern
                        for pattern in patterns
                        if re.search(
                            pattern,
                            normalized,
                            re.IGNORECASE,
                        )
                    ),
                    None,
                )

                if not matched_pattern:
                    continue

                identity = (incident_type, start, end)

                if identity in seen:
                    continue

                seen.add(identity)

                description_evidence = {
                    "evidence_type": "EVENT_DESCRIPTION",
                    "evidence_text": sentence,
                    "start_offset": start,
                    "end_offset": end,
                }

                location = self._extract_location(
                    sentence,
                    start,
                )

                dates = self._extract_event_dates(
                    sentence,
                    start,
                )

                entities = self._extract_entities(
                    sentence,
                    start,
                )

                commodities = self._extract_commodities(
                    sentence,
                    start,
                )

                evidence = [
                    description_evidence,
                    *location["evidence"],
                    *dates["evidence"],
                    *entities["evidence"],
                    *commodities["evidence"],
                ]

                incidents.append({
                    "incident_type": incident_type,
                    "title": self._build_title(
                        incident_type,
                        sentence,
                    ),
                    "description": sentence,
                    "event_country": location["event_country"],
                    "event_location": location["event_location"],
                    "event_start_date": dates["event_start_date"],
                    "event_end_date": dates["event_end_date"],
                    "affected_entities": entities["entities"],
                    "commodities": commodities["commodities"],
                    "operational_impact": self.OPERATIONAL_IMPACTS[
                        incident_type
                    ],
                    "evidence_status": "REPORTED",
                    "extraction_method": "RULE_BASED",
                    "extraction_version": self.RULE_VERSION,
                    "evidence": evidence,
                })

        incidents = self._group_incident_candidates(incidents)

        return {
            "status": (
                "INCIDENTS_FOUND"
                if incidents
                else "NO_INCIDENTS_FOUND"
            ),
            "article_title": title,
            "incident_count": len(incidents),
            "incidents": incidents,
            "rule_version": self.RULE_VERSION,
        }

    @staticmethod
    def _normalized_identity(value: Any) -> str:
        if value is None:
            return ""

        return re.sub(
            r"\s+",
            " ",
            str(value).casefold().strip(),
        )

    @classmethod
    def _shared_structured_evidence(
        cls,
        first: dict[str, Any],
        second: dict[str, Any],
    ) -> bool:

        first_entities = {
            cls._normalized_identity(item.get("normalized_name"))
            for item in first.get("affected_entities", [])
            if item.get("normalized_name")
        }

        second_entities = {
            cls._normalized_identity(item.get("normalized_name"))
            for item in second.get("affected_entities", [])
            if item.get("normalized_name")
        }

        first_commodities = {
            cls._normalized_identity(item.get("normalized_name"))
            for item in first.get("commodities", [])
            if item.get("normalized_name")
        }

        second_commodities = {
            cls._normalized_identity(item.get("normalized_name"))
            for item in second.get("commodities", [])
            if item.get("normalized_name")
        }

        return bool(
            first_entities.intersection(second_entities)
            or first_commodities.intersection(second_commodities)
        )

    @classmethod
    def _can_group_incidents(
        cls,
        first: dict[str, Any],
        second: dict[str, Any],
    ) -> bool:

        first_location = cls._normalized_identity(
            first.get("event_location")
        )
        second_location = cls._normalized_identity(
            second.get("event_location")
        )

        first_country = cls._normalized_identity(
            first.get("event_country")
        )
        second_country = cls._normalized_identity(
            second.get("event_country")
        )

        # Require explicit, matching location and date information.
        if not first_location or not second_location:
            return False

        if not first.get("event_start_date"):
            return False

        if not second.get("event_start_date"):
            return False

        if (
            first.get("incident_type")
            != second.get("incident_type")
        ):
            return False

        if first_location != second_location:
            return False

        if first_country != second_country:
            return False

        if (
            first.get("event_start_date")
            != second.get("event_start_date")
        ):
            return False

        if (
            first.get("event_end_date")
            != second.get("event_end_date")
        ):
            return False

        return cls._shared_structured_evidence(first, second)

    @classmethod
    def _merge_unique_records(
        cls,
        existing: list[dict[str, Any]],
        incoming: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:

        merged = list(existing)
        seen = {
            cls._normalized_identity(item.get("normalized_name"))
            for item in existing
            if item.get("normalized_name")
        }

        for item in incoming:
            key = cls._normalized_identity(
                item.get("normalized_name")
            )

            if key and key in seen:
                continue

            merged.append(item)

            if key:
                seen.add(key)

        return merged

    @classmethod
    def _group_incident_candidates(
        cls,
        incidents: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:

        grouped = []

        for candidate in incidents:
            matching_group = next(
                (
                    group
                    for group in grouped
                    if cls._can_group_incidents(
                        group,
                        candidate,
                    )
                ),
                None,
            )

            if matching_group is None:
                grouped.append(candidate)
                continue

            matching_group["evidence"].extend(
                candidate.get("evidence", [])
            )

            matching_group["affected_entities"] = (
                cls._merge_unique_records(
                    matching_group.get("affected_entities", []),
                    candidate.get("affected_entities", []),
                )
            )

            matching_group["commodities"] = (
                cls._merge_unique_records(
                    matching_group.get("commodities", []),
                    candidate.get("commodities", []),
                )
            )

        return grouped

    @staticmethod
    def _sentences(text: str):
        """
        Split on sentence-ending punctuation, not ordinary line breaks.
        Preserve exact offsets into the original article.
        """

        pattern = re.compile(r"[^.!?]+(?:[.!?]+|$)")

        for match in pattern.finditer(text):
            start, end = match.span()
            sentence = match.group().strip()

            if not sentence:
                continue

            leading = len(match.group()) - len(match.group().lstrip())
            trailing = len(match.group()) - len(match.group().rstrip())

            actual_start = start + leading
            actual_end = end - trailing

            yield (
                text[actual_start:actual_end],
                actual_start,
                actual_end,
            )

    def _is_negated(self, sentence: str) -> bool:
        return any(
            re.search(pattern, sentence, re.IGNORECASE)
            for pattern in self.NEGATION_PATTERNS
        )

    @staticmethod
    def _build_title(
        incident_type: str,
        sentence: str,
    ) -> str:

        readable_type = incident_type.replace("_", " ").title()

        return f"{readable_type}: {sentence[:120]}"
