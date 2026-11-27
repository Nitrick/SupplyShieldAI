
import json
from pathlib import Path

import pandas as pd

# Resolve paths relative to the project root.
PROJECT_ROOT = Path(__file__).resolve().parent.parent

CSV_PATH = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "syndelay"
    / "syndelay"
    / "data"
    / "syndelay_v1.csv"
)

REPORT_PATH = (
    PROJECT_ROOT
    / "reports"
    / "data-quality"
    / "syndelay_audit.json"
)

ID_FIELDS = [
    "order_id",
    "customer_id",
    "order_customer_id",
    "order_item_id",
    "product_card_id",
]

REQUIRED_FIELDS = [
    "order_id",
    "customer_id",
    "product_card_id",
    "order_date",
    "shipping_date",
    "label",
]


def main():
    if not CSV_PATH.exists():
        raise FileNotFoundError(
            f"Dataset not found: {CSV_PATH}"
        )

    # Read identifier columns as strings to preserve their values.
    df = pd.read_csv(
        CSV_PATH,
        dtype={field: "string" for field in ID_FIELDS},
    )

    missing_columns = [
        field for field in REQUIRED_FIELDS
        if field not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Required columns are missing: {missing_columns}"
        )

    # Count missing values in required fields.
    missing_values = (
    df.isna()
    .sum()
    .astype(int)
    .to_dict()
    )

    missing_values_in_required_fields = {
    field: missing_values[field]
    for field in REQUIRED_FIELDS
    }

    # Count labels.
    label_counts = {
        str(label): int(count)
        for label, count in df["label"].value_counts(
            dropna=False
        ).items()
    }

    # Analyze identifier uniqueness and fractional values.
    identifier_summary = {}

    for field in ID_FIELDS:
        values = df[field].dropna()
        numeric_values = pd.to_numeric(
            values, errors="coerce"
        )

        fractional = (
            numeric_values.notna()
            & (
                (numeric_values - numeric_values.round()).abs()
                > 0.000001
            )
        )

        identifier_summary[field] = {
            "unique_values": int(values.nunique()),
            "repeated_occurrences": int(
                len(values) - values.nunique()
            ),
            "fractional_values": int(fractional.sum()),
            "missing_values": int(df[field].isna().sum()),
        }

    # Inspect repeated order IDs without grouping the whole
    # DataFrame into Python objects.
    order_counts = df["order_id"].value_counts(
        dropna=True
    )

    repeated_orders = order_counts[order_counts > 1]

    # Compare the two customer fields as observed strings.
    customer_comparable = (
        df["customer_id"].notna()
        & df["order_customer_id"].notna()
    )

    customer_mismatches = int(
        (
            df.loc[customer_comparable, "customer_id"]
            != df.loc[customer_comparable, "order_customer_id"]
        ).sum()
    )

    # Check chronology using the numeric date values.
    order_dates = pd.to_numeric(
        df["order_date"], errors="coerce"
    )
    shipping_dates = pd.to_numeric(
        df["shipping_date"], errors="coerce"
    )

    valid_dates = (
        order_dates.notna() & shipping_dates.notna()
    )

    shipping_before_order = int(
        (
            valid_dates
            & (shipping_dates < order_dates)
        ).sum()
    )

    # Convert OLE Automation serial dates provisionally.
    # This does not overwrite or modify the source CSV.
    order_dates_readable = pd.to_datetime(
        order_dates,
        unit="D",
        origin="1899-12-30",
        errors="coerce",
    )

    shipping_dates_readable = pd.to_datetime(
        shipping_dates,
        unit="D",
        origin="1899-12-30",
        errors="coerce",
    )

    report = {
        "dataset": "SynDelay",
        "synthetic_data": True,
        "source_file": str(CSV_PATH),
        "total_rows": int(len(df)),
        "total_columns": int(len(df.columns)),
        "columns": df.columns.tolist(),
        "label_counts": label_counts,
        "missing_values_by_column": missing_values,
        "missing_values_in_required_fields": (
              missing_values_in_required_fields
	),
        "identifier_summary": identifier_summary,
        "repeated_order_id_groups": int(
            len(repeated_orders)
        ),
        "extra_order_id_occurrences": int(
            (repeated_orders - 1).sum()
        ),
        "customer_id_comparable_rows": int(
            customer_comparable.sum()
        ),
        "customer_id_mismatches": customer_mismatches,
        "shipping_before_order": shipping_before_order,
        "invalid_order_dates": int(
            order_dates_readable.isna().sum()
        ),
        "invalid_shipping_dates": int(
            shipping_dates_readable.isna().sum()
        ),
        "limitations": [
            "The dataset is synthetic.",
            "Identifier meanings have not been fully verified.",
            "Repeated order IDs are not automatically data errors.",
            "Customer identifier differences require schema clarification.",
            "Date conversion is provisional pending source verification.",
        ],
    }

    REPORT_PATH.parent.mkdir(
        parents=True, exist_ok=True
    )

    REPORT_PATH.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print("SynDelay data-quality audit completed.")
    print(f"Rows: {len(df):,}")
    print(f"Columns: {len(df.columns)}")
    print(
        "Repeated order ID groups: "
        f"{report['repeated_order_id_groups']:,}"
    )
    print(
        "Customer ID mismatches: "
        f"{customer_mismatches:,}"
    )
    print(f"Report saved to: {REPORT_PATH}")


if __name__ == "__main__":
    main()
