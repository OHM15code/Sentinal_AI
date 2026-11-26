"""
fine_tuning.py
──────────────
Hybrid DistilBERT + Structured-MLP fine-tuning for Chicago crime classification.

Architecture (from hybrid_distilbert_crime_architecture.md):
    TEXT BRANCH          → DistilBERT encoder  → 768-d
    STRUCTURED BRANCH    → Dense + ReLU        →  64-d
    CONCAT (832-d)       → Dense + ReLU + Drop → Output (num_classes)

Usage:
    python src/fine_tuning.py                          # full run
    python src/fine_tuning.py --sample_frac 0.01       # quick test on 1 %
"""

import os
import json
import math
import time
import argparse
import numpy as np
import pandas as pd
import joblib
from scipy import sparse as sp_sparse

import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader
from transformers import DistilBertTokenizer, DistilBertModel

# ── Paths ────────────────────────────────────────────────────────────────────
RAW_DATA_PATH  = os.path.join("data", "train", "chicago_crime.csv")
ARTIFACTS_DIR  = os.path.join("artifacts")
CHECKPOINT_DIR = os.path.join("artifacts", "checkpoints")
os.makedirs(CHECKPOINT_DIR, exist_ok=True)


# ═══════════════════════════════════════════════════════════════════════════
#  1.  DATASET
# ═══════════════════════════════════════════════════════════════════════════

class CrimeDataset(Dataset):
    """
    Lazily tokenises text and converts sparse structured features to dense
    row-by-row to avoid materialising 27 GiB dense matrices in memory.
    """

    def __init__(
        self,
        texts: list[str],
        structured_sparse: sp_sparse.csr_matrix,
        labels: np.ndarray,
        tokenizer: DistilBertTokenizer,
        max_length: int = 128,
    ):
        self.texts = texts
        self.structured = structured_sparse  # kept sparse
        self.labels = labels
        self.tokenizer = tokenizer
        self.max_length = max_length

    def __len__(self):
        return len(self.labels)

    def __getitem__(self, idx):
        # ── Text branch ──────────────────────────────────────────────────
        encoding = self.tokenizer(
            self.texts[idx],
            max_length=self.max_length,
            padding="max_length",
            truncation=True,
            return_tensors="pt",
        )
        input_ids      = encoding["input_ids"].squeeze(0)       # (max_length,)
        attention_mask  = encoding["attention_mask"].squeeze(0)  # (max_length,)

        # ── Structured branch (sparse → dense for single row) ────────────
        struct_row = np.asarray(
            self.structured[idx].todense(), dtype=np.float32
        ).squeeze(0)
        struct_tensor = torch.from_numpy(struct_row)

        # ── Label ────────────────────────────────────────────────────────
        label = torch.tensor(self.labels[idx], dtype=torch.long)

        return input_ids, attention_mask, struct_tensor, label


# ═══════════════════════════════════════════════════════════════════════════
#  2.  MODEL
# ═══════════════════════════════════════════════════════════════════════════

class HybridDistilBertClassifier(nn.Module):
    """
    Hybrid architecture:
        text   → DistilBERT [CLS]  → 768-d
        struct → Dense + ReLU      →  64-d
        concat (832-d) → Dense + ReLU + Dropout → Output
    """

    def __init__(
        self,
        num_classes: int,
        struct_input_dim: int,
        struct_hidden_dim: int = 64,
        fusion_hidden_dim: int = 256,
        dropout: float = 0.3,
        freeze_bert_epochs: int = 1,
    ):
        super().__init__()

        # ── Text branch ──────────────────────────────────────────────────
        self.distilbert = DistilBertModel.from_pretrained(
            "distilbert/distilbert-base-uncased"
        )
        self.text_dim = self.distilbert.config.hidden_size  # 768

        # ── Structured branch ────────────────────────────────────────────
        self.struct_mlp = nn.Sequential(
            nn.Linear(struct_input_dim, struct_hidden_dim),
            nn.ReLU(),
        )

        # ── Fusion / classifier head ────────────────────────────────────
        fused_dim = self.text_dim + struct_hidden_dim  # 768 + 64 = 832
        self.classifier = nn.Sequential(
            nn.Linear(fused_dim, fusion_hidden_dim),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(fusion_hidden_dim, num_classes),
        )

        self.freeze_bert_epochs = freeze_bert_epochs
        self._bert_frozen = False
        print(f"[Model] Initialized HybridDistilBertClassifier: DistilBERT ({self.text_dim}) + Struct ({struct_input_dim} -> {struct_hidden_dim}) -> Fused ({fused_dim} -> {num_classes} classes)")

    # ── Freeze / unfreeze helpers ────────────────────────────────────────
    def freeze_bert(self):
        for p in self.distilbert.parameters():
            p.requires_grad = False
        self._bert_frozen = True
        print("  DistilBERT backbone frozen (parameters locked).")

    def unfreeze_bert(self):
        for p in self.distilbert.parameters():
            p.requires_grad = True
        self._bert_frozen = False
        print("  DistilBERT backbone unfrozen (all layers trainable).")

    # ── Forward ──────────────────────────────────────────────────────────
    def forward(self, input_ids, attention_mask, struct_features):
        # Text representation (CLS token)
        bert_out = self.distilbert(
            input_ids=input_ids, attention_mask=attention_mask
        )
        text_repr = bert_out.last_hidden_state[:, 0, :]  # (B, 768)

        # Structured representation
        struct_repr = self.struct_mlp(struct_features)     # (B, 64)

        # Fuse and classify
        fused = torch.cat([text_repr, struct_repr], dim=1)  # (B, 832)
        logits = self.classifier(fused)                     # (B, num_classes)
        return logits


# ═══════════════════════════════════════════════════════════════════════════
#  3.  DATA LOADING HELPERS
# ═══════════════════════════════════════════════════════════════════════════

def _load_raw_dataframe(path: str = RAW_DATA_PATH) -> pd.DataFrame:
    """Load the raw CSV and apply the same cleaning as data_preprocessing.py."""
    print(f"[Data] Loading raw CSV from '{path}'...")
    required_cols = [
        "primary_type", "month", "day_of_week", "hour",
        "latitude", "longitude", "location_description", "domestic", "description",
    ]
    df = pd.read_csv(path, usecols=required_cols)
    raw_count = len(df)
    print(f"[Data] Loaded {raw_count:,} raw records.")
    df["location_description"] = df["location_description"].fillna("").astype(str)
    df["description"]          = df["description"].fillna("").astype(str)
    df.dropna(
        subset=["primary_type", "month", "hour", "latitude", "longitude"],
        inplace=True,
    )
    df["domestic"] = df["domestic"].astype(bool)
    cleaned_df = df.reset_index(drop=True)
    print(f"[Data] Cleaning complete: {len(cleaned_df):,} records remaining ({raw_count - len(cleaned_df):,} dropped).")
    return cleaned_df


def _split_indices(df: pd.DataFrame):
    """
    Reproduce the exact same split as data_preprocessing.py (70/20/10)
    so row indices align with the saved .npz / .npy arrays.
    """
    from sklearn.model_selection import train_test_split

    print("[Data] Generating 70/20/10 stratified split indices on target 'primary_type'...")
    indices = np.arange(len(df))
    y = df["primary_type"]

    idx_train, idx_temp = train_test_split(
        indices, test_size=0.30, random_state=42, stratify=y,
    )
    y_temp = y.iloc[idx_temp]
    idx_test, idx_val = train_test_split(
        idx_temp, test_size=1 / 3, random_state=42, stratify=y_temp,
    )
    print(f"[Data] Split indices ready: Train={len(idx_train):,}, Val={len(idx_val):,}, Test={len(idx_test):,}")
    return idx_train, idx_val, idx_test


def _build_text_inputs(df: pd.DataFrame, indices: np.ndarray) -> list[str]:
    """
    Combine description + location_description into a single string
    per the architecture doc format.
    """
    sub = df.iloc[indices]
    texts = (
        "Incident: " + sub["description"]
        + ". Location: " + sub["location_description"] + "."
    ).tolist()
    return texts


def prepare_datasets(
    raw_csv_path: str = RAW_DATA_PATH,
    tokenizer: DistilBertTokenizer | None = None,
    max_length: int = 128,
    sample_frac: float | None = None,
):
    """
    Build train / val / test CrimeDataset objects.
    Loads sparse structured features from artifacts and raw text from CSV.
    """
    if tokenizer is None:
        print("[Setup] Initializing DistilBertTokenizer ('distilbert/distilbert-base-uncased')...")
        tokenizer = DistilBertTokenizer.from_pretrained(
            "distilbert/distilbert-base-uncased"
        )

    # ── Raw text ─────────────────────────────────────────────────────────
    df = _load_raw_dataframe(raw_csv_path)
    idx_train, idx_val, idx_test = _split_indices(df)

    # ── Structured features (sparse, from preprocessing step) ────────────
    print(f"[Setup] Loading preprocessed sparse structured matrices from '{ARTIFACTS_DIR}'...")
    X_train_sp = sp_sparse.load_npz(os.path.join(ARTIFACTS_DIR, "X_train.npz"))
    X_val_sp   = sp_sparse.load_npz(os.path.join(ARTIFACTS_DIR, "X_val.npz"))
    X_test_sp  = sp_sparse.load_npz(os.path.join(ARTIFACTS_DIR, "X_test.npz"))
    print(f"[Setup] Structured matrices loaded: Train={X_train_sp.shape}, Val={X_val_sp.shape}, Test={X_test_sp.shape}")

    # ── Labels ───────────────────────────────────────────────────────────
    print(f"[Setup] Loading target labels from '{ARTIFACTS_DIR}'...")
    y_train = np.load(os.path.join(ARTIFACTS_DIR, "y_train.npy"))
    y_val   = np.load(os.path.join(ARTIFACTS_DIR, "y_val.npy"))
    y_test  = np.load(os.path.join(ARTIFACTS_DIR, "y_test.npy"))

    # ── Text inputs ──────────────────────────────────────────────────────
    print("[Setup] Formatting combined text inputs: 'Incident: {desc}. Location: {loc}.'...")
    texts_train = _build_text_inputs(df, idx_train)
    texts_val   = _build_text_inputs(df, idx_val)
    texts_test  = _build_text_inputs(df, idx_test)

    # ── Optional sub-sampling (for prototyping) ──────────────────────────
    if sample_frac is not None and 0 < sample_frac < 1:
        print(f"[Setup] Subsampling dataset to {sample_frac:.2%} of original size...")
        def _subsample(texts, sp_mat, labels, frac):
            n = max(1, int(len(labels) * frac))
            rng = np.random.RandomState(42)
            sel = rng.choice(len(labels), size=n, replace=False)
            sel.sort()
            return [texts[i] for i in sel], sp_mat[sel], labels[sel]

        texts_train, X_train_sp, y_train = _subsample(
            texts_train, X_train_sp, y_train, sample_frac
        )
        texts_val, X_val_sp, y_val = _subsample(
            texts_val, X_val_sp, y_val, sample_frac
        )
        texts_test, X_test_sp, y_test = _subsample(
            texts_test, X_test_sp, y_test, sample_frac
        )
        print(f"[Setup] Subsampled sizes: Train={len(y_train):,}, Val={len(y_val):,}, Test={len(y_test):,}")

    # ── Build datasets ───────────────────────────────────────────────────
    print("[Setup] Instantiating CrimeDataset objects...")
    train_ds = CrimeDataset(texts_train, X_train_sp, y_train, tokenizer, max_length)
    val_ds   = CrimeDataset(texts_val,   X_val_sp,   y_val,   tokenizer, max_length)
    test_ds  = CrimeDataset(texts_test,  X_test_sp,  y_test,  tokenizer, max_length)

    struct_dim = X_train_sp.shape[1]
    num_classes = int(max(y_train.max(), y_val.max(), y_test.max()) + 1)
    print(f"[Setup] Datasets ready: Structured dim={struct_dim}, Target classes={num_classes}")

    return train_ds, val_ds, test_ds, struct_dim, num_classes


# ═══════════════════════════════════════════════════════════════════════════
#  4.  TRAINING LOOP
# ═══════════════════════════════════════════════════════════════════════════

def train_one_epoch(
    model: HybridDistilBertClassifier,
    loader: DataLoader,
    criterion: nn.Module,
    optimizer: torch.optim.Optimizer,
    device: torch.device,
    accumulation_steps: int = 4,
    log_every: int = 200,
) -> float:
    """Train for one epoch with gradient accumulation. Returns avg loss."""
    model.train()
    running_loss = 0.0
    total_samples = 0
    optimizer.zero_grad()
    start_time = time.time()

    for step, (input_ids, attention_mask, struct_feat, labels) in enumerate(loader):
        input_ids      = input_ids.to(device)
        attention_mask  = attention_mask.to(device)
        struct_feat     = struct_feat.to(device)
        labels          = labels.to(device)

        logits = model(input_ids, attention_mask, struct_feat)
        loss = criterion(logits, labels) / accumulation_steps
        loss.backward()

        if (step + 1) % accumulation_steps == 0 or (step + 1) == len(loader):
            optimizer.step()
            optimizer.zero_grad()

        batch_size = labels.size(0)
        running_loss += loss.item() * accumulation_steps * batch_size
        total_samples += batch_size

        if (step + 1) % log_every == 0 or (step + 1) == len(loader):
            avg = running_loss / total_samples
            elapsed = time.time() - start_time
            rate = total_samples / max(elapsed, 1e-5)
            print(f"    Step [{step + 1:>5d}/{len(loader)}] | Loss: {avg:.4f} | Processed: {total_samples:,} samples ({rate:.1f} samples/s)")

    return running_loss / total_samples


@torch.no_grad()
def evaluate(
    model: HybridDistilBertClassifier,
    loader: DataLoader,
    criterion: nn.Module,
    device: torch.device,
) -> tuple[float, float, float]:
    """Evaluate on a data loader. Returns (loss, accuracy, macro_f1)."""
    model.eval()
    running_loss = 0.0
    all_preds, all_labels = [], []
    eval_start = time.time()

    for input_ids, attention_mask, struct_feat, labels in loader:
        input_ids      = input_ids.to(device)
        attention_mask  = attention_mask.to(device)
        struct_feat     = struct_feat.to(device)
        labels          = labels.to(device)

        logits = model(input_ids, attention_mask, struct_feat)
        loss = criterion(logits, labels)

        running_loss += loss.item() * labels.size(0)
        preds = logits.argmax(dim=1)
        all_preds.append(preds.cpu().numpy())
        all_labels.append(labels.cpu().numpy())

    avg_loss = running_loss / sum(len(p) for p in all_preds)
    all_preds  = np.concatenate(all_preds)
    all_labels = np.concatenate(all_labels)

    accuracy = (all_preds == all_labels).mean()

    # Macro F1
    from sklearn.metrics import f1_score
    macro_f1 = f1_score(all_labels, all_preds, average="macro", zero_division=0)
    print(f"  Evaluation finished in {time.time() - eval_start:.1f}s: Loss={avg_loss:.4f}, Accuracy={accuracy:.4f}, Macro F1={macro_f1:.4f}")

    return avg_loss, accuracy, macro_f1


# ═══════════════════════════════════════════════════════════════════════════
#  5.  MAIN
# ═══════════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(description="Fine-tune Hybrid DistilBERT")
    parser.add_argument("--raw_csv",         type=str,   default=RAW_DATA_PATH)
    parser.add_argument("--epochs",          type=int,   default=5)
    parser.add_argument("--batch_size",      type=int,   default=64)
    parser.add_argument("--max_length",      type=int,   default=128)
    parser.add_argument("--lr_bert",         type=float, default=2e-5,
                        help="Learning rate for DistilBERT parameters")
    parser.add_argument("--lr_head",         type=float, default=1e-3,
                        help="Learning rate for new layers")
    parser.add_argument("--weight_decay",    type=float, default=1e-2)
    parser.add_argument("--accumulation",    type=int,   default=4,
                        help="Gradient accumulation steps")
    parser.add_argument("--freeze_epochs",   type=int,   default=1,
                        help="Epochs to keep DistilBERT frozen")
    parser.add_argument("--patience",        type=int,   default=2,
                        help="Early-stopping patience (epochs)")
    parser.add_argument("--sample_frac",     type=float, default=None,
                        help="Fraction of data to use (for quick tests)")
    parser.add_argument("--num_workers",     type=int,   default=0)
    args = parser.parse_args()

    print("=" * 60)
    print("  Starting Hybrid DistilBERT Fine-Tuning Pipeline")
    print("=" * 60)
    print(f"Config: epochs={args.epochs}, batch_size={args.batch_size}, lr_bert={args.lr_bert}, lr_head={args.lr_head}, accumulation={args.accumulation}, max_length={args.max_length}")

    if not torch.cuda.is_available():
        raise RuntimeError(
            "\n" + "!" * 70 + "\n"
            "CUDA is NOT available! You have a CPU-only PyTorch build installed.\n"
            "Fix: Reinstall PyTorch with CUDA support inside your venv:\n\n"
            "  pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121\n\n"
            "Then re-run this script.\n"
            + "!" * 70
        )

    device = torch.device("cuda")
    torch.backends.cudnn.benchmark = True
    gpu_name = torch.cuda.get_device_name(0)
    gpu_mem = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)
    print(f"Device: {device} ({gpu_name}, {gpu_mem:.2f} GB VRAM)")

    # ── Data ─────────────────────────────────────────────────────────────
    tokenizer = DistilBertTokenizer.from_pretrained(
        "distilbert/distilbert-base-uncased"
    )
    train_ds, val_ds, test_ds, struct_dim, num_classes = prepare_datasets(
        raw_csv_path=args.raw_csv,
        tokenizer=tokenizer,
        max_length=args.max_length,
        sample_frac=args.sample_frac,
    )
    print(f"\n[Data] Split sizes: Train={len(train_ds):,} | Val={len(val_ds):,} | Test={len(test_ds):,}")
    print(f"[Data] Feature dimensions: Structured={struct_dim} | Target classes={num_classes}")

    train_loader = DataLoader(
        train_ds, batch_size=args.batch_size, shuffle=True,
        num_workers=args.num_workers, pin_memory=True,
    )
    val_loader = DataLoader(
        val_ds, batch_size=args.batch_size * 2, shuffle=False,
        num_workers=args.num_workers, pin_memory=True,
    )
    print(f"[Data] DataLoaders: Train batches={len(train_loader):,}, Val batches={len(val_loader):,}")

    # ── Model ────────────────────────────────────────────────────────────
    model = HybridDistilBertClassifier(
        num_classes=num_classes,
        struct_input_dim=struct_dim,
        freeze_bert_epochs=args.freeze_epochs,
    ).to(device)

    total_params = sum(p.numel() for p in model.parameters())
    trainable_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    print(f"[Model] Total parameters: {total_params:,} | Trainable: {trainable_params:,}")

    # ── Differential learning rates ──────────────────────────────────────
    bert_params = list(model.distilbert.parameters())
    head_params = (
        list(model.struct_mlp.parameters())
        + list(model.classifier.parameters())
    )
    optimizer = torch.optim.AdamW([
        {"params": bert_params, "lr": args.lr_bert},
        {"params": head_params, "lr": args.lr_head},
    ], weight_decay=args.weight_decay)
    print(f"[Train] Optimizer: AdamW (BERT LR={args.lr_bert}, Head LR={args.lr_head}, Weight Decay={args.weight_decay})")

    criterion = nn.CrossEntropyLoss()

    # ── Training ─────────────────────────────────────────────────────────
    best_val_f1  = 0.0
    patience_ctr = 0
    history = []
    training_start = time.time()

    for epoch in range(1, args.epochs + 1):
        epoch_start = time.time()
        print(f"\n{'='*60}")
        print(f"Epoch {epoch}/{args.epochs}")
        print(f"{'='*60}")

        # Freeze / unfreeze DistilBERT
        if epoch <= args.freeze_epochs:
            if not model._bert_frozen:
                model.freeze_bert()
                print("  State: DistilBERT is FROZEN for initial warmup.")
        else:
            if model._bert_frozen:
                model.unfreeze_bert()
                print("  State: DistilBERT is UNFROZEN for full fine-tuning.")

        train_loss = train_one_epoch(
            model, train_loader, criterion, optimizer, device,
            accumulation_steps=args.accumulation,
        )
        print(f"  Training epoch {epoch} finished (Train Loss: {train_loss:.4f}). Running validation...")
        val_loss, val_acc, val_f1 = evaluate(model, val_loader, criterion, device)

        epoch_record = {
            "epoch": epoch,
            "train_loss": round(train_loss, 5),
            "val_loss": round(val_loss, 5),
            "val_acc": round(val_acc, 5),
            "val_macro_f1": round(val_f1, 5),
        }
        history.append(epoch_record)
        epoch_duration = time.time() - epoch_start
        print(
            f"  Epoch {epoch}/{args.epochs} Summary [{epoch_duration:.1f}s]: "
            f"Train Loss={train_loss:.4f} | "
            f"Val Loss={val_loss:.4f} | "
            f"Val Acc={val_acc:.4f} | "
            f"Val Macro F1={val_f1:.4f}"
        )

        # ── Checkpoint best model ────────────────────────────────────────
        if val_f1 > best_val_f1:
            print(f"  ✓ Validation Macro F1 improved: {best_val_f1:.4f} -> {val_f1:.4f}")
            best_val_f1 = val_f1
            patience_ctr = 0
            ckpt_path = os.path.join(CHECKPOINT_DIR, "best_model.pt")
            torch.save({
                "epoch": epoch,
                "model_state_dict": model.state_dict(),
                "optimizer_state_dict": optimizer.state_dict(),
                "val_loss": val_loss,
                "val_acc": val_acc,
                "val_macro_f1": val_f1,
                "struct_dim": struct_dim,
                "num_classes": num_classes,
            }, ckpt_path)
            print(f"  ✓ Saved new best model checkpoint to '{ckpt_path}'")
        else:
            patience_ctr += 1
            print(f"  ✗ No validation improvement ({val_f1:.4f} <= {best_val_f1:.4f}). Early stopping counter: {patience_ctr}/{args.patience}")
            if patience_ctr >= args.patience:
                print(f"  Early stopping triggered after {args.patience} epochs without improvement.")
                break

    total_training_time = time.time() - training_start
    print(f"\nTotal training time: {total_training_time / 60:.2f} minutes.")

    # ── Save training history ────────────────────────────────────────────
    history_path = os.path.join(ARTIFACTS_DIR, "training_history.json")
    with open(history_path, "w") as f:
        json.dump(history, f, indent=2)
    print(f"Training history saved → {history_path}")

    # ── Final evaluation on test set with best checkpoint ────────────────
    print("\n" + "=" * 60)
    print("Loading best checkpoint for final evaluation on test set...")
    ckpt = torch.load(
        os.path.join(CHECKPOINT_DIR, "best_model.pt"),
        map_location=device,
        weights_only=False,
    )
    model.load_state_dict(ckpt["model_state_dict"])
    print(f"Loaded checkpoint from Epoch {ckpt['epoch']} (Best Val Macro F1: {ckpt['val_macro_f1']:.4f})")

    test_loader = DataLoader(
        test_ds, batch_size=args.batch_size * 2, shuffle=False,
        num_workers=args.num_workers, pin_memory=True,
    )
    test_loss, test_acc, test_f1 = evaluate(model, test_loader, criterion, device)
    print("=" * 60)
    print(f"FINAL TEST EVALUATION: Loss={test_loss:.4f} | Accuracy={test_acc:.4f} | Macro F1={test_f1:.4f}")
    print("=" * 60)

    # Persist test metrics alongside history
    test_metrics = {
        "test_loss": round(test_loss, 5),
        "test_acc": round(test_acc, 5),
        "test_macro_f1": round(test_f1, 5),
        "best_epoch": ckpt["epoch"],
    }
    with open(os.path.join(ARTIFACTS_DIR, "test_metrics.json"), "w") as f:
        json.dump(test_metrics, f, indent=2)
    print(f"Test metrics saved to '{os.path.join(ARTIFACTS_DIR, 'test_metrics.json')}'")

    print("\nFine-tuning pipeline completed successfully ✓")


if __name__ == "__main__":
    main()
