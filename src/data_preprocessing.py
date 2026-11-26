import pandas as pd
import numpy as np
import joblib
import os
from scipy import sparse as sp_sparse

from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder, StandardScaler, OrdinalEncoder
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer


# ── Paths ────────────────────────────────────────────────────────────────────
RAW_DATA_PATH = os.path.join("data", "train", "chicago_crime.csv")
ARTIFACTS_DIR = os.path.join("artifacts")
os.makedirs(ARTIFACTS_DIR, exist_ok=True)


# ── 1. Load ──────────────────────────────────────────────────────────────────
def load_data(path: str = RAW_DATA_PATH) -> pd.DataFrame:
    """Load the raw CSV and keep only the required columns."""
    required_cols = [
        "primary_type",
        "month",
        "day_of_week",
        "hour",
        "latitude",
        "longitude",
        "location_description",
        "domestic",
        "description",
    ]
    df = pd.read_csv(path, usecols=required_cols)
    return df


# ── 2. Basic cleaning ───────────────────────────────────────────────────────
def clean_data(df: pd.DataFrame) -> pd.DataFrame:
    """
    Drop rows with missing critical values, fill text NaNs with empty strings,
    and ensure correct dtypes.
    """
    df = df.copy()

    # Fill missing text with empty string (TF-IDF needs strings)
    df["location_description"] = df["location_description"].fillna("").astype(str)
    df["description"] = df["description"].fillna("").astype(str)

    # Drop rows where numeric / target columns are missing
    df.dropna(
        subset=["primary_type", "month", "hour", "latitude", "longitude"],
        inplace=True,
    )

    # Ensure boolean dtype
    df["domestic"] = df["domestic"].astype(bool)

    return df.reset_index(drop=True)


# ── 3. Stratified train / validation / test split (70 / 20 / 10) ────────────
def split_data(df: pd.DataFrame):
    """
    Two-stage stratified split on target `primary_type`:
      Stage 1: 70 % train  vs  30 % temp
      Stage 2: temp → 20 % test  +  10 % validation
               (2/3 of 30 % = 20 %, 1/3 of 30 % = 10 %)

    Returns X_train, X_val, X_test, y_train, y_val, y_test.
    """
    X = df.drop(columns=["primary_type"])
    y = df["primary_type"]

    # Stage 1: 70 % train, 30 % temp
    X_train, X_temp, y_train, y_temp = train_test_split(
        X, y,
        test_size=0.30,
        random_state=42,
        stratify=y,
    )

    # Stage 2: split temp into test (2/3 → 20 % overall) and val (1/3 → 10 % overall)
    X_test, X_val, y_test, y_val = train_test_split(
        X_temp, y_temp,
        test_size=1 / 3,          # 1/3 of 30 % = 10 %
        random_state=42,
        stratify=y_temp,
    )

    return X_train, X_val, X_test, y_train, y_val, y_test


# ── 4. Encode the target ────────────────────────────────────────────────────
def encode_target(y_train: pd.Series, y_val: pd.Series, y_test: pd.Series):
    """
    Label-encode the target variable `primary_type`.
    Fit only on training data; transform val and test.
    Returns encoded arrays and the fitted LabelEncoder.
    """
    le = LabelEncoder()
    y_train_enc = le.fit_transform(y_train)
    y_val_enc = le.transform(y_val)
    y_test_enc = le.transform(y_test)
    return y_train_enc, y_val_enc, y_test_enc, le


# ── 5. Build the feature-preprocessing pipeline ─────────────────────────────
def build_preprocessor() -> ColumnTransformer:
    """
    Build a ColumnTransformer that applies:
      • TF-IDF  →  location_description, description
      • OrdinalEncoder  →  day_of_week  (categorical string)
      • SimpleImputer + StandardScaler  →  month, hour, latitude, longitude
      • Pass-through  →  domestic  (already boolean / binary)
    """

    # --- Text features (TF-IDF) ---
    tfidf_location = TfidfVectorizer(
        max_features=300,
        stop_words="english",
        ngram_range=(1, 2),
        sublinear_tf=True,
        dtype=np.float32,
    )
    tfidf_description = TfidfVectorizer(
        max_features=300,
        stop_words="english",
        ngram_range=(1, 2),
        sublinear_tf=True,
        dtype=np.float32,
    )

    # --- Categorical feature ---
    day_order = [
        ["Monday", "Tuesday", "Wednesday", "Thursday",
         "Friday", "Saturday", "Sunday"]
    ]
    ordinal_day = OrdinalEncoder(
        categories=day_order,
        handle_unknown="use_encoded_value",
        unknown_value=-1,
    )

    # --- Numeric features (impute median then scale) ---
    numeric_pipeline = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
    ])

    preprocessor = ColumnTransformer(
        transformers=[
            ("tfidf_loc",   tfidf_location,   "location_description"),
            ("tfidf_desc",  tfidf_description, "description"),
            ("ordinal_day", ordinal_day,       ["day_of_week"]),
            ("num",         numeric_pipeline,  ["month", "hour", "latitude", "longitude"]),
            ("bool",        "passthrough",     ["domestic"]),
        ],
        remainder="drop",
        verbose_feature_names_out=True,
    )

    return preprocessor


# ── 6. Main entry-point ─────────────────────────────────────────────────────
def preprocess(data_path: str = RAW_DATA_PATH):
    """
    Full preprocessing pipeline:
      1. Load & clean
      2. Stratified split (70 / 20 / 10 on primary_type)
      3. Encode the target (fit on train only)
      4. Fit the ColumnTransformer on training data, transform all sets
      5. Save processed arrays + artifacts for downstream modelling
    """
    # ── Load & clean ─────────────────────────────────────────────────────
    df = load_data(data_path)
    df = clean_data(df)

    print(f"Dataset shape after cleaning: {df.shape}")
    print(f"Target class distribution:\n{df['primary_type'].value_counts()}\n")

    # ── Split ────────────────────────────────────────────────────────────
    X_train, X_val, X_test, y_train, y_val, y_test = split_data(df)
    print(f"Train size: {X_train.shape[0]}  |  Val size: {X_val.shape[0]}  |  Test size: {X_test.shape[0]}")

    # ── Encode target ────────────────────────────────────────────────────
    y_train_enc, y_val_enc, y_test_enc, label_encoder = encode_target(
        y_train, y_val, y_test
    )

    # ── Build & fit preprocessor (fit on train only) ─────────────────────
    preprocessor = build_preprocessor()
    X_train_processed = preprocessor.fit_transform(X_train)
    X_val_processed = preprocessor.transform(X_val)
    X_test_processed = preprocessor.transform(X_test)

    # Ensure sparse CSR float32 (memory-safe for ~6 M rows)
    if sp_sparse.issparse(X_train_processed):
        X_train_processed = sp_sparse.csr_matrix(X_train_processed, dtype=np.float32)
    if sp_sparse.issparse(X_val_processed):
        X_val_processed = sp_sparse.csr_matrix(X_val_processed, dtype=np.float32)
    if sp_sparse.issparse(X_test_processed):
        X_test_processed = sp_sparse.csr_matrix(X_test_processed, dtype=np.float32)

    print(f"Processed feature matrix shape (train): {X_train_processed.shape}")
    print(f"Processed feature matrix shape (val):   {X_val_processed.shape}")
    print(f"Processed feature matrix shape (test):  {X_test_processed.shape}")

    # ── Persist artefacts ────────────────────────────────────────────────
    joblib.dump(preprocessor,   os.path.join(ARTIFACTS_DIR, "preprocessor.joblib"))
    joblib.dump(label_encoder,  os.path.join(ARTIFACTS_DIR, "label_encoder.joblib"))

    # Save sparse feature matrices (avoids dense conversion OOM)
    sp_sparse.save_npz(os.path.join(ARTIFACTS_DIR, "X_train.npz"), X_train_processed)
    sp_sparse.save_npz(os.path.join(ARTIFACTS_DIR, "X_val.npz"),   X_val_processed)
    sp_sparse.save_npz(os.path.join(ARTIFACTS_DIR, "X_test.npz"),  X_test_processed)
    np.save(os.path.join(ARTIFACTS_DIR, "y_train.npy"), y_train_enc)
    np.save(os.path.join(ARTIFACTS_DIR, "y_val.npy"),   y_val_enc)
    np.save(os.path.join(ARTIFACTS_DIR, "y_test.npy"),  y_test_enc)

    print(f"\nArtifacts saved to '{ARTIFACTS_DIR}/'")

    return (
        X_train_processed, X_val_processed, X_test_processed,
        y_train_enc, y_val_enc, y_test_enc,
        preprocessor, label_encoder,
    )


if __name__ == "__main__":
    preprocess("data/train/chicago_crime.csv")