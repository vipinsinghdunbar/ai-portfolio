"""P1 evaluation runner (P1-E1), the file reader, and the baseline's transform hints."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from onboarding.ai.baseline import SourceColumn, detect_number_format, suggest_transform
from onboarding.domain import load_catalogue
from onboarding.eval.__main__ import main as eval_main
from onboarding.eval.metrics import (
    apply_transform,
    critical_field_accuracy,
    equivalent,
    field_mapping_accuracy,
    hallucinated_mapping_rate,
    unmapped_mandatory_recall,
)
from onboarding.eval.runner import baseline_mapper, run
from onboarding.ingest.read import decode, read_csv, read_file, unpivot
from onboarding.synthetic.splits import write_eval_datasets
from portfolio_evalkit import Split

CAT = load_catalogue()
GOLD: dict[str, Any] = {
    "columns": [
        {"column": "No", "bt": "BT-1"},
        {"column": "Date", "bt": "BT-2", "transform": {"parse_date": "%d-%m-%Y"}},
        {"column": "Amt", "bt": "BT-131",
         "transform": {"parse_decimal": {"decimal": ",", "thousands": "."}}},
    ],
    "derived": [{"bt": "BT-3", "rule": "380"}, {"bt": "BT-27", "rule": "partner"}],
}  # fmt: skip
SAMPLES = {"No": ["A-1"], "Date": ["02-03-2026"], "Amt": ["1.234,50"]}


def pred(mapping: dict[str, Any]) -> dict[str, Any]:
    return {"mapping": mapping, "samples": SAMPLES}


def test_transforms_and_equivalence() -> None:
    assert apply_transform({"parse_date": "%d-%m-%Y"}, "02-03-2026") == date(2026, 3, 2)
    dec = {"parse_decimal": {"decimal": ",", "thousands": "."}}
    assert apply_transform(dec, "1.234,50") == Decimal("1234.50")
    assert apply_transform({"map": {"I25": "S"}}, "I25") == "S"
    assert apply_transform({"map": {}}, "X") == ("error", "X")
    rate = {"vat_category_from_rate": {"25": "S", "0": "Z"}}
    assert apply_transform(rate, "25%") == "S"
    assert apply_transform(None, " x ") == "x"
    assert equivalent({"parse_date": "%d-%m-%Y"}, {"parse_date": "%d-%m-%Y"}, ["01-02-2026"])
    assert not equivalent({"parse_date": "%d-%m-%Y"}, {"parse_date": "%m-%d-%Y"}, ["01-02-2026"])


def test_field_and_critical_accuracy() -> None:
    perfect = pred({
        "BT-1": {"column": "No"},
        "BT-2": {"column": "Date", "transform": {"parse_date": "%d-%m-%Y"}},
        "BT-131": {"column": "Amt", "transform": GOLD["columns"][2]["transform"]},
    })  # fmt: skip
    assert field_mapping_accuracy(perfect, GOLD) == 1.0
    assert critical_field_accuracy(perfect, GOLD) == 1.0
    wrong_transform = pred({
        "BT-1": {"column": "No"},
        "BT-2": {"column": "Date", "transform": {"parse_date": "%m-%d-%Y"}},
        "BT-131": {"column": "Amt", "transform": None},
    })  # fmt: skip
    assert field_mapping_accuracy(wrong_transform, GOLD) == pytest.approx(1 / 3)
    assert critical_field_accuracy(wrong_transform, GOLD) == 0.0  # BT-2 and BT-131 critical


def test_unmapped_recall_and_hallucination() -> None:
    honest = pred({"BT-1": {"column": "No"}})
    invented = pred({"BT-1": {"column": "No"}, "BT-27": {"column": "Amt"}})
    absent = {d["bt"] for d in GOLD["derived"] if CAT.get(d["bt"]).mandatory}
    assert absent == {"BT-3", "BT-27"}
    assert unmapped_mandatory_recall(honest, GOLD) == 1.0
    assert unmapped_mandatory_recall(invented, GOLD) == 0.5
    assert hallucinated_mapping_rate(honest, GOLD) == 0.0
    assert hallucinated_mapping_rate(invented, GOLD) == 0.5
    assert hallucinated_mapping_rate(pred({}), GOLD) == 0.0


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        (["1.234,50", "7,25"], {"decimal": ",", "thousands": "."}),
        (["2,261.14", "15.5"], {"decimal": ".", "thousands": ","}),
        (["13804,51"], {"decimal": ",", "thousands": ""}),
        (["877.05", "3"], {"decimal": ".", "thousands": ""}),
        (["1.234.567"], {"decimal": ",", "thousands": "."}),
    ],
)
def test_detect_number_format(values: list[str], expected: dict[str, str]) -> None:
    assert detect_number_format(values) == expected


def test_suggest_transform() -> None:
    date_col = SourceColumn(name="d", examples=("21.04.2026", "30.04.2026"))
    assert suggest_transform(CAT.get("BT-2"), date_col) == {"parse_date": "%d.%m.%Y"}
    amt = SourceColumn(name="a", examples=("1904,07",))
    assert suggest_transform(CAT.get("BT-131"), amt) == {
        "parse_decimal": {"decimal": ",", "thousands": ""}
    }
    assert suggest_transform(CAT.get("BT-153"), SourceColumn(name="t", examples=("x",))) is None
    assert suggest_transform(CAT.get("BT-2"), SourceColumn(name="d", examples=())) is None


def test_reader_decodes_and_skips_preamble() -> None:
    assert decode("æøå".encode())[1] == "utf-8"
    assert decode("æøå".encode("cp1252"))[1] == "cp1252"
    assert decode(b"\xef\xbb\xbfa")[1] == "utf-8-sig"
    cols = read_csv(b"# SYNTHETIC\nA;B\n1;x\n2;y\n")
    assert [c.name for c in cols] == ["A", "B"]
    assert cols[0].examples == ("1", "2")


def test_unpivot_collapses_repeated_line_columns() -> None:
    header = ["No", "Qty 1", "Price 1", "Qty 2", "Price 2", "Address 2"]
    rows = [["A", "1", "10", "2", "20", "x"], ["B", "3", "30", "", "", "y"]]
    cols = {c.name: c for c in unpivot(header, rows)}
    assert cols["Qty"].level == "line"
    assert cols["Qty"].examples == ("1", "2", "3")
    assert "Address 2" in cols  # a lone indexed name stays as it is
    flat = unpivot(["Address 2", "No"], [["x", "1"]])
    assert [c.name for c in flat] == ["Address 2", "No"]


def test_unsupported_file(tmp_path: Path) -> None:
    (tmp_path / "x.pdf").write_bytes(b"%PDF")
    with pytest.raises(ValueError, match="unsupported"):
        read_file(tmp_path / "x.pdf")


@pytest.fixture(scope="module")
def dataset(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("p1eval")
    write_eval_datasets(root / "eval", root / "heldout", seed=2, files=1, invoices=3)
    return root / "eval"


def test_oracle_mapper_scores_perfectly(dataset: Path) -> None:
    """A mapper that returns the gold mapping must score 1.0: proves the metric plumbing."""
    gold = {
        json.loads(line)["input"]["file"]: json.loads(line)["expected"]
        for line in (dataset / "dev.jsonl").read_text().splitlines()
    }

    def oracle(path: Path) -> dict[str, Any]:
        g = gold[path.relative_to(dataset).as_posix()]
        cols = {c.name: list(c.examples) for c in read_file(path)}
        mapping = {
            c["bt"]: {"column": c["column"], "transform": c.get("transform")} for c in g["columns"]
        }
        return {"mapping": mapping, "samples": cols}

    ev = run(dataset, Split.DEV, mapper=oracle)
    for m in ("field_mapping_accuracy", "critical_field_accuracy", "unmapped_mandatory_recall"):
        assert ev.over_layouts[m]["mean"] == 1.0, m
    assert ev.over_layouts["hallucinated_mapping_rate"]["mean"] == 0.0


def test_baseline_run_produces_per_layout_table(dataset: Path, tmp_path: Path) -> None:
    ev = run(dataset, Split.DEV)
    assert {r.template_id for r in ev.per_layout} == {
        json.loads(x)["input"]["template_id"]
        for x in (dataset / "dev.jsonl").read_text().splitlines()
    }
    assert ev.result.headline == {}  # draft labels never reach the headline
    assert len(ev.worst) == 5
    assert baseline_mapper(
        dataset / json.loads((dataset / "dev.jsonl").read_text().splitlines()[0])["input"]["file"]
    )["mapping"]
    eval_main(["--data", str(dataset), "--split", "dev", "--out", str(tmp_path / "r")])
    report = (tmp_path / "r" / "per_layout.md").read_text()
    assert "SAMPLE DATA" in report
    assert (tmp_path / "r" / "evaluation.json").exists()


def test_cli_refuses_heldout(dataset: Path) -> None:
    with pytest.raises(SystemExit):
        eval_main(["--data", str(dataset), "--split", "heldout"])
