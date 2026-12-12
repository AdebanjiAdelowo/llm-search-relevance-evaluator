import hashlib
import json

import pytest

from relevance import dataset
from relevance.benchmark import load, normalized


def test_pilot_dataset_excludes_test_queries_and_is_reproducible(tmp_path, monkeypatch):
    duckdb = pytest.importorskip("duckdb")
    raw = tmp_path / "raw"
    raw.mkdir()
    with duckdb.connect() as db:
        db.execute("""
            CREATE TABLE examples AS SELECT
                row_number() OVER () AS example_id,
                'query ' || query_number AS query,
                query_number AS product_id,
                locale AS product_locale,
                label AS esci_label,
                CASE WHEN query_number <= 4 THEN 'test' ELSE 'train' END AS split
            FROM range(100) q(query_number), unnest(['us', 'es', 'jp']) l(locale),
                 unnest(['E', 'S', 'C', 'I']) g(label)
        """)
        db.execute("""
            CREATE TABLE products AS SELECT DISTINCT product_id, product_locale,
                'Product ' || product_id AS product_title,
                '' AS product_description, '' AS product_bullet_point,
                '' AS product_brand, '' AS product_color FROM examples
        """)
        for table in ("examples", "products"):
            name = raw / f"shopping_queries_dataset_{table}.parquet"
            db.table(table).write_parquet(str(name))
            monkeypatch.setitem(dataset.FILES, table, hashlib.sha256(name.read_bytes()).hexdigest())
    first, second, final = (tmp_path / name for name in ("first", "second", "final"))
    dataset.build(raw, first, 1, 42, pilot=True)
    dataset.build(raw, second, 1, 42, pilot=True)
    dataset.build(raw, final, 1, 42)
    assert (first / "pilot.jsonl").read_bytes() == (second / "pilot.jsonl").read_bytes()
    splits = [
        load(path / f"{split}.jsonl", split)
        for path, split in [(first, "dev"), (first, "pilot"), (final, "test")]
    ]
    assert all(len(items) == 12 for items in splits)
    dev, pilot, test = [{normalized(item.query) for item in items} for items in splits]
    assert not (dev & pilot or pilot & test or dev & test)
    exposed = tmp_path / "exposed.jsonl"
    exposed.write_text("".join(item.model_dump_json() + "\n" for item in splits[2][:3]))
    blocked = {normalized(item.query) for item in splits[2][:3]}
    fresh = tmp_path / "fresh"
    dataset.build(raw, fresh, 1, 42, exclude=exposed)
    rebuilt = load(fresh / "test.jsonl", "test") + load(fresh / "dev.jsonl", "dev")
    assert len(rebuilt) == 24
    assert not blocked & {normalized(item.query) for item in rebuilt}
    manifest = json.loads((fresh / "manifest.json").read_text())
    assert manifest["excluded_sha256"] == hashlib.sha256(exposed.read_bytes()).hexdigest()
    assert (
        manifest["sample_sha256"]["test"]
        == hashlib.sha256((fresh / "test.jsonl").read_bytes()).hexdigest()
    )
