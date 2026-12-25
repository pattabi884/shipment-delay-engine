
"""
build_features.py

Builds the model's training table with one row per labelled order.

Part 1: Load SQL results and collapse seller history.
Part 2: Merge, transform, and validate order-level features.
"""

import pandas as pd

from shipment_delay.db import run_sql_file


# ---------------------------------------------------------------------
# STEP 1: Load SQL results
# ---------------------------------------------------------------------
def load_inputs():

    label_df = run_sql_file("label.sql")
    items_df = run_sql_file("order_items_summary.sql")
    seller_df = run_sql_file("seller_history.sql")
    same_state_df = run_sql_file("same_state.sql")

    # Convert Decimal values to floats.
    # Missing values remain NaN.
    seller_df["seller_late_rate"] = (
        seller_df["seller_late_rate"].astype(float)
    )

    return label_df, items_df, seller_df, same_state_df


# ---------------------------------------------------------------------
# STEP 2: Collapse seller history to one row per order
# ---------------------------------------------------------------------
def collapse_seller_history(seller_df):

    # A. Select the riskiest seller per order.
    # Tie-break using the seller with more historical orders.
    riskiest_df = (
        seller_df
        .sort_values(
            by=["seller_late_rate", "seller_past_orders"],
            ascending=[False, False]
        )
        .drop_duplicates(subset="order_id", keep="first")
        [["order_id", "seller_late_rate", "seller_past_orders"]]
    )

    # B. Count sellers without historical orders per order.
    no_history_df = (
        seller_df
        .assign(
            no_history=seller_df["seller_late_rate"].isna().astype(int)
        )
        .groupby("order_id")["no_history"]
        .sum()
        .reset_index(name="n_sellers_without_history")
    )

    # C. Combine both results.
    seller_order_df = pd.merge(
        riskiest_df,
        no_history_df,
        on="order_id",
        how="left"
    )

    return seller_order_df


# ---------------------------------------------------------------------
# STEP 3: Build the complete feature table
# ---------------------------------------------------------------------
def build_features_table(
    label_df,
    items_df,
    seller_order_df,
    same_state_df
):

    # A. Merge all four SQL results.
    merged_df = pd.merge(
        label_df,
        items_df,
        on="order_id",
        how="left"
    )

    merged_df = pd.merge(
        merged_df,
        seller_order_df,
        on="order_id",
        how="left"
    )

    merged_df = pd.merge(
        merged_df,
        same_state_df,
        on="order_id",
        how="left"
    )

    # B. Convert date columns to datetime.
    merged_df["purchased_at"] = pd.to_datetime(
        merged_df["purchased_at"]
    )

    merged_df["promised_date"] = pd.to_datetime(
        merged_df["promised_date"]
    )

    # C. Create date features.
    merged_df["promised_days"] = (
        merged_df["promised_date"] - merged_df["purchased_at"]
    ).dt.days

    merged_df["purchase_day_of_week"] = (
        merged_df["purchased_at"].dt.day_of_week
    )

    # D. Drop columns no longer needed.
    merged_df = merged_df.drop(
        columns=[
            "delivered_date",
            "promised_date",
            "earliest_shipping_limit"
        ]
    )

    return merged_df


# ---------------------------------------------------------------------
# STEP 4: Run and validate
# ---------------------------------------------------------------------
def main():

    # Load inputs.
    label_df, items_df, seller_df, same_state_df = load_inputs()

    print("Input shapes:")
    print("Labels:", label_df.shape)
    print("Items:", items_df.shape)
    print("Seller history:", seller_df.shape)
    print("Same state:", same_state_df.shape)

    # Collapse seller history.
    seller_order_df = collapse_seller_history(seller_df)

    print("\nSeller history summary:")
    print(
        seller_order_df["n_sellers_without_history"]
        .value_counts()
        .sort_index()
    )

    # Build the final feature table.
    features_df = build_features_table(
        label_df,
        items_df,
        seller_order_df,
        same_state_df
    )

    # Validate row count and uniqueness.
    assert features_df["order_id"].is_unique
    assert len(features_df) == len(label_df)

    # Validate required feature coverage.
    assert features_df["total_items"].isna().sum() == 0
    assert features_df["same_state"].isna().sum() == 0

    # Validate date features.
    assert (features_df["promised_days"] >= 0).all()
    assert features_df["purchase_day_of_week"].between(0, 6).all()

    # Seller history can legitimately be missing for new sellers.
    print(
        "\nMissing seller late rates:",
        features_df["seller_late_rate"].isna().sum()
    )

    print("\nPurchase day distribution:")
    print(
        features_df["purchase_day_of_week"]
        .value_counts()
        .sort_index()
    )

    print("\nFinal feature table:", features_df.shape)

    print("\nFirst five rows:")
    print(features_df.head())

    print("\nOK: Feature table built and validated.")


if __name__ == "__main__":
    main()
