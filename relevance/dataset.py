"""Build bounded, reproducible ESCI development and held-out samples."""

import argparse
import hashlib
import json
from pathlib import Path

from relevance.schema import Example

REVISION = "7916cdf6ab75a462e77f20ab40428a10923998d5"
FILES = {
    "examples": "4a735b693b4a424a6fc67f5be6e4c811495c488bbf66d02a602d308b2744263a",
    "products": "25124442d064d64b26f74082d6fa09438d679efc0c183cf28d19064a2b65a265",
}


def build(raw: Path, output: Path, per_cell: int, seed: int, pilot: bool = False) -> None:
    import duckdb

    if per_cell < 1:
        raise ValueError("per_cell must be positive.")
    paths = {}
    for kind, expected in FILES.items():
        path = raw / f"shopping_queries_dataset_{kind}.parquet"
        with path.open("rb") as source:
            if hashlib.file_digest(source, "sha256").hexdigest() != expected:
                raise ValueError(f"Unexpected SHA-256 for {path}")
        paths[kind] = str(path)
    output.mkdir(parents=True, exist_ok=True)
    evaluation_split = "pilot" if pilot else "test"
    with duckdb.connect(
        config={
            "memory_limit": "1GB",
            "threads": "2",
            "max_temp_directory_size": "3GB",
            "temp_directory": str(output / "duckdb-temp"),
        }
    ) as db:
        cursor = db.execute(
            """
            WITH normalized AS (
                SELECT *, lower(nfc_normalize(regexp_replace(trim(query), '\\s+', ' ', 'g'))) AS q
                FROM read_parquet(?)
                WHERE esci_label IN ('E', 'S', 'C', 'I') AND trim(query) <> ''
                    AND length(trim(query)) <= 512
            ), heldout AS (
                SELECT DISTINCT q FROM normalized WHERE split = 'test'
            ), eligible AS (
                SELECT *, CASE
                    WHEN split = 'test' THEN 'test'
                    WHEN left(sha256(q), 1) IN ('0', '1', '2', '3') THEN 'pilot'
                    ELSE 'dev'
                END AS subset
                FROM normalized
                WHERE split = 'test' OR (split = 'train' AND q NOT IN (SELECT q FROM heldout))
            ), sampled AS (
                SELECT * FROM eligible WHERE subset IN ('dev', ?)
                QUALIFY row_number() OVER (
                    PARTITION BY subset, product_locale, esci_label
                    ORDER BY sha256(concat(?, ':', example_id)), example_id
                ) <= ?
            )
            SELECT cast(example_id AS VARCHAR) AS id, query, sampled.product_locale AS locale,
                   left(coalesce(p.product_title, ''), 1024) AS title,
                   left(coalesce(p.product_description, ''), 4096) AS description,
                   left(coalesce(p.product_bullet_point, ''), 2048) AS bullets,
                   left(coalesce(p.product_brand, ''), 256) AS brand,
                   left(coalesce(p.product_color, ''), 256) AS color,
                   esci_label AS label, subset AS split
            FROM sampled LEFT JOIN read_parquet(?) p USING (product_id, product_locale)
            ORDER BY subset, locale, label, id
        """,
            [paths["examples"], evaluation_split, seed, per_cell, paths["products"]],
        )
        columns = [column[0] for column in cursor.description]
        records = [
            Example.model_validate(dict(zip(columns, row, strict=True)))
            for row in cursor.fetchall()
        ]
    counts = {}
    for record in records:
        key = f"{record.split}/{record.locale}/{record.label}"
        counts[key] = counts.get(key, 0) + 1
    if len(counts) != 24 or any(count != per_cell for count in counts.values()):
        raise ValueError(f"Insufficient cells or duplicate catalogue joins: {counts}")
    for split in ("dev", evaluation_split):
        (output / f"{split}.jsonl").write_text(
            "".join(item.model_dump_json() + "\n" for item in records if item.split == split),
            encoding="utf-8",
        )
    (output / "manifest.json").write_text(
        json.dumps(
            {
                "revision": REVISION,
                "sha256": FILES,
                "seed": seed,
                "evaluation_split": evaluation_split,
                "counts": counts,
            },
            indent=2,
        )
        + "\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--per-cell", type=int, default=5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--pilot", action="store_true")
    args = parser.parse_args()
    build(args.raw, args.output, args.per_cell, args.seed, args.pilot)


if __name__ == "__main__":
    main()
