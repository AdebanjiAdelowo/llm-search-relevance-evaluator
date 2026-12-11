import json
from pathlib import Path

from relevance.benchmark import Config, run


def test_offline_benchmark(tmp_path):
    fixtures = Path(__file__).with_name("fixtures")
    config = Config(dataset="synthetic", experiments=["A", "D", "E", "F", "G", "H"], threshold=0.9)
    reports = tmp_path / "report"
    report = run(config, fixtures / "dev.jsonl", fixtures / "test.jsonl", reports)
    assert report["experiments"]["F"]["n"] == 4
    assert report["experiments"]["G"]["coverage"] == 0
    assert report["experiments"]["G"]["selective_accuracy"] is None
    assert report["experiments"]["F"]["calibration"] == report["experiments"]["G"]["calibration"]
    assert report["robustness"]["H/embedded_instruction"]["flip_rate"] == 0
    for name in ("calibration.svg", "coverage_risk.svg", "confusion.svg"):
        assert (reports / name).read_text().startswith("<svg")
    rows = json.loads((reports / "predictions.json").read_text())
    assert {row["status"] for row in rows["G"]} == {"abstained"}
