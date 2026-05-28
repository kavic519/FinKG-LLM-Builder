from pathlib import Path

from scripts.process_data import build_base_records, parse_amount, split_investors


ROOT_DIR = Path(__file__).resolve().parents[1]


def test_build_base_records_count_and_dates():
    records = build_base_records(ROOT_DIR / "data" / "SmoothNLP_investment_events_sample_2k.xlsx")

    assert len(records) == 2000
    assert all(len(record["financing_date"]) == 10 for record in records)
    assert all(record["event_id"].startswith("EVT-") for record in records)


def test_parse_amount_keeps_undisclosed_without_numeric_value():
    amount = parse_amount("未披露")

    assert amount["currency"] == "UNDISCLOSED"
    assert amount["amount_value"] is None
    assert amount["is_disclosed"] is False


def test_parse_amount_numeric_rmb():
    amount = parse_amount("3.5亿人民币")

    assert amount["currency"] == "CNY"
    assert amount["amount_value"] == 350000000.0


def test_split_investors_preserves_english_fund_name():
    investors = split_investors(
        "Lightspeed Venture Partners Accel Partners Sway Ventures",
        "SplitA轮获得Lightspeed Venture等800万美元投资",
        "Split",
        "A轮",
        "800万美元",
    )

    assert investors == ["Lightspeed Venture Partners Accel Partners Sway Ventures"]
