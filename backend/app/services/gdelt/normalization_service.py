
from urllib.parse import (
    parse_qsl,
    urlencode,
    urlsplit,
    urlunsplit
)


TRACKING_PARAMETERS = {
    "fbclid",
    "gclid",
    "mc_cid",
    "mc_eid",
}


class GdeltNormalizationService:

    @staticmethod
    def parse_number(value: str):
        if not value:
            return None

        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def parse_integer(value: str):
        if not value:
            return None

        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def normalize_url(url: str | None):
        if not url:
            return None

        try:
            parsed = urlsplit(url.strip())

            if parsed.scheme.lower() not in {"http", "https"}:
                return None

            if not parsed.hostname:
                return None

            scheme = parsed.scheme.lower()
            hostname = parsed.hostname.lower()

            port = parsed.port

            if port and not (
                (scheme == "http" and port == 80)
                or (scheme == "https" and port == 443)
            ):
                hostname = f"{hostname}:{port}"

            query_items = [
                (key, value)
                for key, value in parse_qsl(
                    parsed.query,
                    keep_blank_values=True
                )
                if key.lower() not in TRACKING_PARAMETERS
                and not key.lower().startswith("utm_")
            ]

            query_items.sort()

            return urlunsplit((
                scheme,
                hostname,
                parsed.path or "/",
                urlencode(query_items),
                ""
            ))

        except ValueError:
            return None

    @staticmethod
    def get_domain(url: str | None):
        if not url:
            return None

        try:
            return urlsplit(url).hostname
        except ValueError:
            return None

    @classmethod
    def normalize_record(cls, row: list[str]):
        if len(row) not in {58, 61}:
            raise ValueError(
                f"Expected a 58-column daily or 61-column GDELT 2.0 "
                f"record, received {len(row)}"
            )

        # The local/daily export uses the older 58-column layout. The live
        # GDELT 2.0 fifteen-minute export inserts ADM2 fields into each
        # geography block and therefore has 61 columns. Keep one canonical
        # event shape for the rest of the pipeline while preserving the raw
        # source row for auditability.
        if len(row) == 61:
            action_location_index = 52
            action_country_index = 53
            latitude_index = 56
            longitude_index = 57
            date_added_index = 59
            source_url_index = 60
        else:
            action_location_index = 50
            action_country_index = 51
            latitude_index = 53
            longitude_index = 54
            date_added_index = 56
            source_url_index = 57

        return {
            "event_id": row[0],
            "event_date": row[1],
            "date_added": row[date_added_index],
            "event_code": row[26],
            "base_code": row[27],
            "root_code": row[28],
            "quad_class": row[29],
            "goldstein_scale": cls.parse_number(row[30]),
            "avg_tone": cls.parse_number(row[34]),
            "actor1_name": row[6] or None,
            "actor1_country": row[7] or None,
            "actor2_name": row[16] or None,
            "actor2_country": row[17] or None,
            "action_location": row[action_location_index] or None,
            "action_country": row[action_country_index] or None,
            "latitude": cls.parse_number(row[latitude_index]),
            "longitude": cls.parse_number(row[longitude_index]),
            "num_mentions": cls.parse_integer(row[31]),
            "num_sources": cls.parse_integer(row[32]),
            "num_articles": cls.parse_integer(row[33]),
            "source_url": row[source_url_index] or None,
            "raw_record": row
        }
