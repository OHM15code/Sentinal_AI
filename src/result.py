"""
result.py
─────────
Evaluate the best Hybrid DistilBERT checkpoint on the held-out test set and
produce a comprehensive results report.

Outputs (all saved to artifacts/):
    • test_results.json          – scalar metrics
    • confusion_matrix.png       – normalised confusion matrix heat-map
    • classification_report.txt  – per-class precision / recall / F1
    • per_class_f1.png           – horizontal bar chart of per-class F1

Usage:
    python src/result.py
    python src/result.py --sample_frac 0.01      # quick sanity check
    python src/result.py --top_k 15              # show only top-15 classes
"""

import os
import json
import argparse
import numpy as np

import torch
from torch.utils.data import DataLoader

import matplotlib
matplotlib.use("Agg")                     # headless rendering
import matplotlib.pyplot as plt
import seaborn as sns

from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    top_k_accuracy_score,
)

# Local imports from the fine-tuning module
from fine_tuning import (
    HybridDistilBertClassifier,
    prepare_datasets,
    ARTIFACTS_DIR,
    CHECKPOINT_DIR,
    RAW_DATA_PATH,
)

import joblib


# ═══════════════════════════════════════════════════════════════════════════
#  1.  LOAD BEST MODEL
# ═══════════════════════════════════════════════════════════════════════════

def load_best_model(device: torch.device) -> tuple:
    """Load the best checkpoint and return (model, checkpoint_dict)."""
    ckpt_path = os.path.join(CHECKPOINT_DIR, "best_model.pt")
    if not os.path.isfile(ckpt_path):
        raise FileNotFoundError(
            f"No checkpoint found at {ckpt_path}. "
            "Run fine_tuning.py first."
        )

    ckpt = torch.load(ckpt_path, map_location=device, weights_only=False)

    model = HybridDistilBertClassifier(
        num_classes=ckpt["num_classes"],
        struct_input_dim=ckpt["struct_dim"],
    ).to(device)
    model.load_state_dict(ckpt["model_state_dict"])
    model.eval()

    return model, ckpt


# ═══════════════════════════════════════════════════════════════════════════
#  2.  COLLECT PREDICTIONS
# ═══════════════════════════════════════════════════════════════════════════

@torch.no_grad()
def collect_predictions(
    model: HybridDistilBertClassifier,
    loader: DataLoader,
    device: torch.device,
    num_classes: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Run inference over the entire loader.
    Returns (y_true, y_pred, y_probs) as numpy arrays.
    """
    all_labels, all_preds, all_probs = [], [], []

    for input_ids, attention_mask, struct_feat, labels in loader:
        input_ids      = input_ids.to(device)
        attention_mask  = attention_mask.to(device)
        struct_feat     = struct_feat.to(device)

        logits = model(input_ids, attention_mask, struct_feat)
        probs  = torch.softmax(logits, dim=1)

        all_preds.append(logits.argmax(dim=1).cpu().numpy())
        all_probs.append(probs.cpu().numpy())
        all_labels.append(labels.numpy())

    y_true  = np.concatenate(all_labels)
    y_pred  = np.concatenate(all_preds)
    y_probs = np.concatenate(all_probs)
    return y_true, y_pred, y_probs


# ═══════════════════════════════════════════════════════════════════════════
#  3.  VISUALISATION HELPERS
# ═══════════════════════════════════════════════════════════════════════════

def plot_confusion_matrix(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    class_names: list[str],
    save_path: str,
    top_k: int | None = None,
):
    """Plot and save a normalised confusion matrix heatmap."""
    cm = confusion_matrix(y_true, y_pred)
    cm_norm = cm.astype(float) / cm.sum(axis=1, keepdims=True)

    # Optionally restrict to top-K most frequent classes for readability
    if top_k is not None and top_k < len(class_names):
        class_counts = cm.sum(axis=1)
        top_indices  = np.argsort(class_counts)[::-1][:top_k]
        top_indices.sort()
        cm_norm      = cm_norm[np.ix_(top_indices, top_indices)]
        class_names  = [class_names[i] for i in top_indices]

    fig, ax = plt.subplots(figsize=(max(10, len(class_names) * 0.6),
                                     max(8, len(class_names) * 0.5)))
    sns.heatmap(
        cm_norm,
        annot=True if len(class_names) <= 25 else False,
        fmt=".2f",
        cmap="Blues",
        xticklabels=class_names,
        yticklabels=class_names,
        ax=ax,
        vmin=0,
        vmax=1,
    )
    ax.set_xlabel("Predicted", fontsize=12)
    ax.set_ylabel("True", fontsize=12)
    ax.set_title("Normalised Confusion Matrix", fontsize=14)
    plt.xticks(rotation=45, ha="right", fontsize=8)
    plt.yticks(rotation=0, fontsize=8)
    plt.tight_layout()
    plt.savefig(save_path, dpi=150)
    plt.close()
    print(f"  Confusion matrix saved → {save_path}")


def plot_per_class_f1(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    class_names: list[str],
    save_path: str,
    top_k: int | None = None,
):
    """Horizontal bar chart of per-class F1 scores."""
    f1s = f1_score(y_true, y_pred, average=None, zero_division=0)
    order = np.argsort(f1s)[::-1]

    if top_k is not None:
        order = order[:top_k]

    names  = [class_names[i] for i in order]
    values = [f1s[i] for i in order]

    fig, ax = plt.subplots(figsize=(8, max(4, len(names) * 0.35)))
    colors = plt.cm.viridis(np.linspace(0.3, 0.9, len(names)))
    ax.barh(range(len(names)), values, color=colors)
    ax.set_yticks(range(len(names)))
    ax.set_yticklabels(names, fontsize=8)
    ax.invert_yaxis()
    ax.set_xlabel("F1 Score", fontsize=12)
    ax.set_title("Per-Class F1 Score", fontsize=14)
    ax.set_xlim(0, 1.05)
    for i, v in enumerate(values):
        ax.text(v + 0.01, i, f"{v:.3f}", va="center", fontsize=7)
    plt.tight_layout()
    plt.savefig(save_path, dpi=150)
    plt.close()
    print(f"  Per-class F1 chart saved → {save_path}")


# ═══════════════════════════════════════════════════════════════════════════
#  4.  MAIN
# ═══════════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(description="Evaluate best checkpoint")
    parser.add_argument("--raw_csv",      type=str,   default=RAW_DATA_PATH)
    parser.add_argument("--batch_size",   type=int,   default=128)
    parser.add_argument("--max_length",   type=int,   default=128)
    parser.add_argument("--sample_frac",  type=float, default=None)
    parser.add_argument("--top_k",        type=int,   default=None,
                        help="Show only top-K classes in plots")
    parser.add_argument("--num_workers",  type=int,   default=0)
    args = parser.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Device: {device}\n")

    # ── Load model ───────────────────────────────────────────────────────
    model, ckpt = load_best_model(device)
    print(
        f"Loaded best checkpoint (epoch {ckpt['epoch']}, "
        f"val_macro_f1={ckpt['val_macro_f1']:.4f})\n"
    )

    # ── Load data ────────────────────────────────────────────────────────
    _, _, test_ds, struct_dim, num_classes = prepare_datasets(
        raw_csv_path=args.raw_csv,
        max_length=args.max_length,
        sample_frac=args.sample_frac,
    )
    test_loader = DataLoader(
        test_ds,
        batch_size=args.batch_size,
        shuffle=False,
        num_workers=args.num_workers,
        pin_memory=True,
    )
    print(f"Test samples: {len(test_ds)}")

    # ── Class names ──────────────────────────────────────────────────────
    le = joblib.load(os.path.join(ARTIFACTS_DIR, "label_encoder.joblib"))
    class_names = list(le.classes_)

    # ── Predictions ──────────────────────────────────────────────────────
    print("Running inference on test set …")
    y_true, y_pred, y_probs = collect_predictions(
        model, test_loader, device, num_classes
    )

    # ── Scalar metrics ───────────────────────────────────────────────────
    acc       = accuracy_score(y_true, y_pred)
    macro_f1  = f1_score(y_true, y_pred, average="macro", zero_division=0)
    weighted_f1 = f1_score(y_true, y_pred, average="weighted", zero_division=0)
    macro_p   = precision_score(y_true, y_pred, average="macro", zero_division=0)
    macro_r   = recall_score(y_true, y_pred, average="macro", zero_division=0)

    # Top-k accuracy (if enough classes)
    top3_acc = None
    top5_acc = None
    if num_classes >= 5:
        top3_acc = top_k_accuracy_score(y_true, y_probs, k=3)
        top5_acc = top_k_accuracy_score(y_true, y_probs, k=5)

    metrics = {
        "test_accuracy":       round(acc, 5),
        "test_macro_f1":       round(macro_f1, 5),
        "test_weighted_f1":    round(weighted_f1, 5),
        "test_macro_precision": round(macro_p, 5),
        "test_macro_recall":   round(macro_r, 5),
        "test_top3_accuracy":  round(top3_acc, 5) if top3_acc is not None else None,
        "test_top5_accuracy":  round(top5_acc, 5) if top5_acc is not None else None,
        "best_epoch":          ckpt["epoch"],
        "num_test_samples":    int(len(y_true)),
        "num_classes":         num_classes,
    }

    print("\n" + "=" * 50)
    print("  TEST RESULTS")
    print("=" * 50)
    for k, v in metrics.items():
        print(f"  {k:28s} : {v}")
    print("=" * 50)

    # ── Save scalar metrics ──────────────────────────────────────────────
    metrics_path = os.path.join(ARTIFACTS_DIR, "test_results.json")
    with open(metrics_path, "w") as f:
        json.dump(metrics, f, indent=2)
    print(f"\n  Metrics saved → {metrics_path}")

    # ── Classification report (text) ─────────────────────────────────────
    report_str = classification_report(
        y_true, y_pred,
        target_names=class_names,
        digits=4,
        zero_division=0,
    )
    report_path = os.path.join(ARTIFACTS_DIR, "classification_report.txt")
    with open(report_path, "w") as f:
        f.write(report_str)
    print(f"  Classification report saved → {report_path}")
    print(f"\n{report_str}")

    # ── Plots ────────────────────────────────────────────────────────────
    plot_confusion_matrix(
        y_true, y_pred, class_names,
        save_path=os.path.join(ARTIFACTS_DIR, "confusion_matrix.png"),
        top_k=args.top_k,
    )
    plot_per_class_f1(
        y_true, y_pred, class_names,
        save_path=os.path.join(ARTIFACTS_DIR, "per_class_f1.png"),
        top_k=args.top_k,
    )

    # ── Training history plot (if available) ─────────────────────────────
    history_path = os.path.join(ARTIFACTS_DIR, "training_history.json")
    if os.path.isfile(history_path):
        with open(history_path) as f:
            history = json.load(f)

        epochs     = [r["epoch"] for r in history]
        train_loss = [r["train_loss"] for r in history]
        val_loss   = [r["val_loss"] for r in history]
        val_f1     = [r["val_macro_f1"] for r in history]

        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.5))

        # Loss curves
        ax1.plot(epochs, train_loss, "o-", label="Train loss", color="#2196F3")
        ax1.plot(epochs, val_loss,   "s-", label="Val loss",   color="#FF5722")
        ax1.set_xlabel("Epoch")
        ax1.set_ylabel("Loss")
        ax1.set_title("Loss over Epochs")
        ax1.legend()
        ax1.grid(True, alpha=0.3)

        # Val F1 curve
        ax2.plot(epochs, val_f1, "D-", label="Val Macro F1", color="#4CAF50")
        ax2.set_xlabel("Epoch")
        ax2.set_ylabel("Macro F1")
        ax2.set_title("Validation Macro F1 over Epochs")
        ax2.legend()
        ax2.grid(True, alpha=0.3)

        plt.tight_layout()
        curves_path = os.path.join(ARTIFACTS_DIR, "training_curves.png")
        plt.savefig(curves_path, dpi=150)
        plt.close()
        print(f"  Training curves saved → {curves_path}")

    print("\nDone ✓")


if __name__ == "__main__":
    main()
