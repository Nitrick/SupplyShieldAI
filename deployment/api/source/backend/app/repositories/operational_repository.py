import json
from functools import lru_cache

from app.core.config import settings


@lru_cache(maxsize=1)
def load_operational_data() -> dict:
    path = settings.operational_data_path

    if not path.exists():
        raise FileNotFoundError(
            f"Operational dataset not found: {path}"
        )

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def reload_operational_data() -> dict:
    load_operational_data.cache_clear()
    return load_operational_data()