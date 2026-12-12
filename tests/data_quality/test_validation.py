
import pandas as pd


def test_required_column_detects_missing_value():
    df = pd.DataFrame({
        "order_id": ["order_1", None, "order_3"]
    })

    assert df["order_id"].isna().sum() == 1


def test_primary_key_detects_duplicate():
    df = pd.DataFrame({
        "order_id": ["order_1", "order_2", "order_1"]
    })

    assert df.duplicated(
        subset=["order_id"]
    ).sum() == 1


def test_price_must_be_positive():
    df = pd.DataFrame({
        "price": [100, 200, 0, -50]
    })

    invalid = df["price"] <= 0

    assert invalid.sum() == 2


def test_valid_price_passes():
    df = pd.DataFrame({
        "price": [100, 200, 300]
    })

    assert (df["price"] > 0).all()
