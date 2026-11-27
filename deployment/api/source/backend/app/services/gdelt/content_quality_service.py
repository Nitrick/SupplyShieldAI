
import re
from typing import Any


class GdeltContentQualityService:
    """
    Deterministic quality gate for extracted article content.

    Evaluates extraction quality independently of supply-chain relevance.
    Detects duplicated sentences rather than penalizing normal word reuse.
    """

    RULE_VERSION = "GDELT-CONTENT-QUALITY-1.2"

    MIN_ACCEPTABLE_WORDS = 150
    MIN_REVIEW_WORDS = 80
    MIN_UNIQUE_WORD_RATIO = 0.25
    MAX_DUPLICATE_SENTENCE_RATIO = 0.25

    BOILERPLATE_PHRASES = (
        "related articles",
        "read more",
        "latest headlines",
        "most popular stories",
        "you may also like",
        "sign up for our newsletter",
        "subscribe to our newsletter",
        "advertisement",
        "cookie policy",
        "privacy policy",
        "all rights reserved",
    )

    PAYWALL_PHRASES = (
        "to continue reading, please subscribe",
        "subscribe to continue reading",
        "unlock this article",
        "subscriber-only content",
        "subscribe now to continue reading",
        "sign in to continue reading",
    )

    STOP_WORDS = {
        "about", "after", "again", "against", "also", "among",
        "and", "are", "because", "been", "before", "being",
        "between", "but", "can", "could", "did", "does",
        "during", "each", "for", "from", "had", "has",
        "have", "her", "here", "him", "his", "how",
        "into", "its", "more", "most", "not", "of",
        "off", "on", "once", "only", "other", "our",
        "out", "over", "said", "same", "she", "should",
        "some", "such", "than", "that", "the", "their",
        "them", "then", "there", "these", "they", "this",
        "those", "through", "under", "until", "very",
        "was", "were", "what", "when", "where", "which",
        "while", "who", "will", "with", "would", "you",
        "your",
    }

    def assess(
        self,
        title: str | None,
        extracted_text: str | None,
    ) -> dict[str, Any]:

        title = (title or "").strip()
        text = (extracted_text or "").strip()

        words = re.findall(
            r"\b[a-zA-Z0-9][a-zA-Z0-9'-]*\b",
            text.lower(),
        )

        word_count = len(words)

        if not text:
            return self._result(
                "LOW_QUALITY_CONTENT",
                "No article text was extracted.",
                word_count,
                0.0,
                [],
            )

        unique_word_ratio = (
            len(set(words)) / word_count
            if word_count
            else 0.0
        )

        lowered_text = re.sub(r"\s+", " ", text.lower())

        boilerplate_matches = [
            phrase
            for phrase in self.BOILERPLATE_PHRASES
            if phrase in lowered_text
        ]

        paywall_matches = [
            phrase
            for phrase in self.PAYWALL_PHRASES
            if phrase in lowered_text
        ]

        title_tokens = {
            token
            for token in re.findall(r"\b[a-zA-Z]{3,}\b", title.lower())
            if token not in self.STOP_WORDS
        }

        content_tokens = set(words)

        title_matches = sorted(
            title_tokens.intersection(content_tokens)
        )

        title_match_ratio = (
            len(title_matches) / len(title_tokens)
            if title_tokens
            else None
        )

        duplicate_sentence_ratio = (
            self._duplicate_sentence_ratio(text)
        )

        reasons = []

        if paywall_matches:
            reasons.append("PAYWALL_OR_SUBSCRIPTION_CONTENT")

        if word_count < self.MIN_REVIEW_WORDS:
            reasons.append("INSUFFICIENT_WORD_COUNT")

            return self._result(
                "LOW_QUALITY_CONTENT",
                "Extracted text is too short for reliable article analysis.",
                word_count,
                unique_word_ratio,
                reasons,
                title_match_ratio,
                title_matches,
                boilerplate_matches,
                duplicate_sentence_ratio,
                paywall_matches=paywall_matches,
            )

        if unique_word_ratio < self.MIN_UNIQUE_WORD_RATIO:
            reasons.append("LOW_UNIQUE_WORD_RATIO")

        if (
            duplicate_sentence_ratio
            > self.MAX_DUPLICATE_SENTENCE_RATIO
        ):
            reasons.append("EXCESSIVE_DUPLICATE_SENTENCES")

        if len(boilerplate_matches) >= 3:
            reasons.append("EXCESSIVE_PAGE_BOILERPLATE")

        if (
            title_match_ratio is not None
            and title_match_ratio <= 0.20
        ):
            reasons.append("TITLE_CONTENT_MISMATCH")

        if word_count < self.MIN_ACCEPTABLE_WORDS:
            reasons.append("LIMITED_ARTICLE_CONTENT")

        if reasons:
            return self._result(
                "REVIEW_REQUIRED",
                "Extracted text requires quality review before context analysis.",
                word_count,
                unique_word_ratio,
                reasons,
                title_match_ratio,
                title_matches,
                boilerplate_matches,
                duplicate_sentence_ratio,
                paywall_matches=paywall_matches,
            )

        return self._result(
            "ACCEPTABLE",
            "Extracted text passed the configured quality checks.",
            word_count,
            unique_word_ratio,
            [],
            title_match_ratio,
            title_matches,
            boilerplate_matches,
            duplicate_sentence_ratio,
        )

    @staticmethod
    def _normalize_sentence(sentence: str) -> str:
        tokens = re.findall(
            r"\b[a-zA-Z0-9][a-zA-Z0-9'-]*\b",
            sentence.lower(),
        )
        return " ".join(tokens)

    @classmethod
    def _duplicate_sentence_ratio(cls, text: str) -> float:
        sentences = re.split(r"(?<=[.!?])\s+", text)

        normalized = [
            cls._normalize_sentence(sentence)
            for sentence in sentences
        ]

        normalized = [
            sentence
            for sentence in normalized
            if len(sentence.split()) >= 5
        ]

        if not normalized:
            return 0.0

        duplicate_count = (
            len(normalized) - len(set(normalized))
        )

        return duplicate_count / len(normalized)

    def _result(
        self,
        status: str,
        reason: str,
        word_count: int,
        unique_word_ratio: float,
        quality_flags: list[str],
        title_match_ratio: float | None = None,
        title_matches: list[str] | None = None,
        boilerplate_matches: list[str] | None = None,
        duplicate_sentence_ratio: float | None = None,
        paywall_matches: list[str] | None = None,
    ) -> dict[str, Any]:

        return {
            "quality_status": status,
            "reason": reason,
            "word_count": word_count,
            "unique_word_ratio": round(unique_word_ratio, 4),
            "title_match_ratio": (
                round(title_match_ratio, 4)
                if title_match_ratio is not None
                else None
            ),
            "title_matches": title_matches or [],
            "duplicate_sentence_ratio": (
                round(duplicate_sentence_ratio, 4)
                if duplicate_sentence_ratio is not None
                else None
            ),
            "paywall_matches": paywall_matches or [],
            "quality_flags": quality_flags,
            "boilerplate_matches": boilerplate_matches or [],
            "rule_version": self.RULE_VERSION,
        }

