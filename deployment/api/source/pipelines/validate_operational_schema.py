
import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

PROJECT_ROOT = Path(__file__).resolve().parent.parent

SCHEMA_PATH = PROJECT_ROOT / "schemas" / "operational-data.schema.json"


def main():
    print("Loading operational data schema...")

    with SCHEMA_PATH.open("r", encoding="utf-8-sig") as file:
        schema = json.load(file)

    Draft202012Validator.check_schema(schema)

    validator = Draft202012Validator(
        schema,
        format_checker=FormatChecker()
    )

    print("Schema JSON syntax: VALID")
    print("JSON Schema Draft 2020-12: VALID")
    print(f"Defined entity contracts: {len(schema['$defs'])}")
    print("Schema validator initialized successfully.")


if __name__ == "__main__":
    main()
