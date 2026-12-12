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


def build(
    raw: Path,
    output: Path,
    per_cell: int,
    seed: int,
    pilot: bool = False,
    exclude: Path | None = None,
) -> None:
    import duckdb

    if per_cell < 1:
        raise ValueError("per_cell must be positive.")
    excluded_queries = (
        [Example.model_validate_json(line).query for line in exclude.read_text().splitlines()]
        if exclude
        else []
    )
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
            "preserve_insertion_order": "false",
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
            ), exposed AS (
                SELECT lower(nfc_normalize(regexp_replace(trim(query), '\\s+', ' ', 'g'))) AS q
                FROM unnest(?::VARCHAR[]) t(query)
            ), eligible AS (
                SELECT *, CASE
                    WHEN split = 'test' THEN 'test'
                    WHEN left(sha256(q), 1) IN ('0', '1', '2', '3') THEN 'pilot'
                    ELSE 'dev'
                END AS subset
                FROM normalized
                WHERE (split = 'test' OR (split = 'train' AND q NOT IN (SELECT q FROM heldout)))
                    AND q NOT IN (SELECT q FROM exposed)
            )
            SELECT cast(example_id AS VARCHAR) AS id, query, product_locale AS locale,
                   cast(product_id AS VARCHAR) AS product_id, esci_label AS label, subset AS split
            FROM eligible WHERE subset IN ('dev', ?)
            QUALIFY row_number() OVER (
                PARTITION BY subset, product_locale, esci_label
                ORDER BY sha256(concat(?, ':', example_id)), example_id
            ) <= ?
            ORDER BY split, locale, label, id
            """,
            [paths["examples"], excluded_queries, evaluation_split, seed, per_cell],
        )
        columns = [column[0] for column in cursor.description]
        sampled = [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]
    products = catalogue_rows(Path(paths["products"]), sampled)
    records = []
    for example in sampled:
        key = example.pop("product_id"), example["locale"]
        if key not in products:
            raise ValueError(f"Missing catalogue row for {key}.")
        records.append(Example.model_validate({**example, **products[key]}))
    counts = {}
    for record in records:
        key = f"{record.split}/{record.locale}/{record.label}"
        counts[key] = counts.get(key, 0) + 1
    if len(counts) != 24 or any(count != per_cell for count in counts.values()):
        raise ValueError(f"Insufficient cells or duplicate catalogue joins: {counts}")
    digests = {}
    for split in ("dev", evaluation_split):
        (output / f"{split}.jsonl").write_text(
            "".join(item.model_dump_json() + "\n" for item in records if item.split == split),
            encoding="utf-8",
        )
        digests[split] = hashlib.sha256((output / f"{split}.jsonl").read_bytes()).hexdigest()
    (output / "manifest.json").write_text(
        json.dumps(
            {
                "revision": REVISION,
                "sha256": FILES,
                "seed": seed,
                "evaluation_split": evaluation_split,
                "counts": counts,
                "sample_sha256": digests,
                "excluded_sha256": hashlib.sha256(exclude.read_bytes()).hexdigest()
                if exclude
                else None,
            },
            indent=2,
        )
        + "\n"
    )


def catalogue_rows(path: Path, sampled: list[dict]) -> dict:
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    # The official catalogue has one oversized row group. Filter fixed-size record
    # batches before converting any values to Python objects.
    keys = {(row["product_id"], row["locale"]) for row in sampled}
    if not keys:
        raise ValueError("No matching examples in the requested splits.")
    ids = pa.array(sorted({product_id for product_id, _ in keys}), type=pa.string())
    fields = {
        "title": ("product_title", 1024),
        "description": ("product_description", 4096),
        "bullets": ("product_bullet_point", 2048),
        "brand": ("product_brand", 256),
        "color": ("product_color", 256),
    }
    columns = ["product_id", "product_locale", *(source for source, _ in fields.values())]
    products = {}
    with pq.ParquetFile(path) as source:
        for batch in source.iter_batches(batch_size=8192, columns=columns, use_threads=False):
            matches = batch.filter(pc.is_in(pc.cast(batch.column(0), pa.string()), value_set=ids))
            for row in matches.to_pylist():
                key = str(row["product_id"]), row["product_locale"]
                if key not in keys:
                    continue
                if key in products:
                    raise ValueError(f"Duplicate catalogue row for {key}.")
                products[key] = {
                    field: (row[column] or "")[:limit] for field, (column, limit) in fields.items()
                }
    return products


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--per-cell", type=int, default=5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--exclude", type=Path)
    args = parser.parse_args()
    build(args.raw, args.output, args.per_cell, args.seed, args.pilot, args.exclude)


if __name__ == "__main__":
    main()
