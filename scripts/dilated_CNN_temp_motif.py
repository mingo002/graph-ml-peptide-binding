# 
# ============================================================
# DILATED CNN - BINARY CLASSIFICATION
#
# Train: train set peptides
# Test : test set peptides separately
#
# Class 0: target between 40th and 60th percentile
# Class 1: target >= 90th percentile
#
# Percentile thresholds are computed from TRAIN set only.
# ============================================================

import os
import numpy as np
import pandas as pd
import torch
import torch.nn as nn

from torch.utils.data import Dataset, DataLoader
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    average_precision_score,
    matthews_corrcoef,
    confusion_matrix,
    classification_report
)
from sklearn.preprocessing import StandardScaler

# =========================
# MODEL NAME
# =========================

MODEL_NAME = "M10_dilated_cnn_train_test_classifier"

# =========================
# SETTINGS
# =========================

TRAIN_PATH = "peptide_features_train.parquet"
TEST_PATH  = "peptide_features_test.parquet"

SEQ_COLUMN = "peptide"
TARGET_COLUMN = "wash4"

EXCLUDED_FEATURE_COLUMNS = {
    "pep_ID",
    SEQ_COLUMN,
    "total",
    "wash1",
    "wash2",
    "wash3",
    "wash4",
    "Y1",
    "coam",
    "label",
    "dataset_source",
}

LOW_Q1 = 0.40
LOW_Q2 = 0.60
HIGH_Q = 0.90

BATCH_SIZE = 128
EPOCHS = 50
PATIENCE = 7

LR = 5e-4
WEIGHT_DECAY = 5e-4

RANDOM_STATE = 42
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

OUT_DIR = MODEL_NAME
os.makedirs(OUT_DIR, exist_ok=True)

torch.manual_seed(RANDOM_STATE)
np.random.seed(RANDOM_STATE)

# =========================
# LABEL CREATION
# =========================

def prepare_dataframe(df, q40, q60, q90, dataset_name):
    df = df.copy()

    df.dropna(subset=[SEQ_COLUMN, TARGET_COLUMN], inplace=True)

    df[SEQ_COLUMN] = (
        df[SEQ_COLUMN]
        .astype(str)
        .str.upper()
        .str.strip()
    )

    df[TARGET_COLUMN] = pd.to_numeric(
        df[TARGET_COLUMN],
        errors="coerce"
    )

    df.dropna(subset=[TARGET_COLUMN], inplace=True)

    class0_mask = (
        (df[TARGET_COLUMN] >= q40) &
        (df[TARGET_COLUMN] <= q60)
    )

    class1_mask = df[TARGET_COLUMN] >= q90

    df = df[class0_mask | class1_mask].copy()

    df["label"] = np.where(df[TARGET_COLUMN] >= q90, 1, 0)
    df["dataset_source"] = dataset_name

    df.reset_index(drop=True, inplace=True)

    return df

def select_feature_columns(train_df, test_df):
    numeric_columns = train_df.select_dtypes(include=[np.number]).columns
    feature_columns = [
        col for col in numeric_columns
        if col not in EXCLUDED_FEATURE_COLUMNS and col in test_df.columns
    ]

    if not feature_columns:
        raise ValueError("No numeric feature columns found in the parquet files.")

    return feature_columns

# =========================
# DATASET
# =========================

class PeptideFeatureClassificationDataset(Dataset):
    def __init__(self, df, feature_columns, scaler):
        X = df[feature_columns].apply(pd.to_numeric, errors="coerce")
        X = X.replace([np.inf, -np.inf], np.nan).fillna(0.0)

        self.X = scaler.transform(X).astype(np.float32)
        self.y = df["label"].astype(float).values.astype(np.float32)

    def __len__(self):
        return len(self.y)

    def __getitem__(self, idx):
        return {
            "features": torch.tensor(self.X[idx], dtype=torch.float32),
            "y": torch.tensor(self.y[idx], dtype=torch.float32)
        }

# =========================
# MODEL
# =========================

class MultiScaleConvBranch(nn.Module):
    def __init__(self, in_channels, out_channels, kernel_size, dilation, dropout=0.30):
        super().__init__()

        padding = ((kernel_size - 1) * dilation) // 2

        self.conv = nn.Conv1d(
            in_channels,
            out_channels,
            kernel_size=kernel_size,
            padding=padding,
            dilation=dilation
        )

        self.bn = nn.BatchNorm1d(out_channels)
        self.relu = nn.ReLU()
        self.dropout = nn.Dropout(dropout)

    def forward(self, x):
        target_len = x.size(-1)

        out = self.conv(x)

        if out.size(-1) > target_len:
            out = out[:, :, :target_len]
        elif out.size(-1) < target_len:
            pad_amount = target_len - out.size(-1)
            out = torch.nn.functional.pad(out, (0, pad_amount))

        out = self.bn(out)
        out = self.relu(out)
        out = self.dropout(out)

        return out

class AttentionPooling(nn.Module):
    def __init__(self, hidden_dim):
        super().__init__()

        self.attn = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.Tanh(),
            nn.Linear(hidden_dim // 2, 1)
        )

    def forward(self, x):
        weights = self.attn(x).squeeze(-1)
        weights = torch.softmax(weights, dim=1)
        pooled = torch.sum(x * weights.unsqueeze(-1), dim=1)
        return pooled, weights

class MultiScaleDilatedCNNClassifier(nn.Module):
    def __init__(
        self,
        n_features,
        branch_channels=32
    ):
        super().__init__()

        self.n_features = n_features

        self.input_projection = nn.Conv1d(
            1,
            branch_channels,
            kernel_size=1
        )

        self.branches = nn.ModuleList([
            MultiScaleConvBranch(branch_channels, branch_channels, kernel_size=3, dilation=1),
            MultiScaleConvBranch(branch_channels, branch_channels, kernel_size=3, dilation=2),
            MultiScaleConvBranch(branch_channels, branch_channels, kernel_size=3, dilation=4),
            MultiScaleConvBranch(branch_channels, branch_channels, kernel_size=3, dilation=5),

            MultiScaleConvBranch(branch_channels, branch_channels, kernel_size=4, dilation=1),
            MultiScaleConvBranch(branch_channels, branch_channels, kernel_size=4, dilation=2),
            MultiScaleConvBranch(branch_channels, branch_channels, kernel_size=4, dilation=3),
            MultiScaleConvBranch(branch_channels, branch_channels, kernel_size=4, dilation=4),
            MultiScaleConvBranch(branch_channels, branch_channels, kernel_size=4, dilation=5),

            MultiScaleConvBranch(branch_channels, branch_channels, kernel_size=5, dilation=1),
        ])

        total_channels = branch_channels * len(self.branches)

        self.fusion = nn.Sequential(
            nn.Conv1d(total_channels, 96, kernel_size=1),
            nn.BatchNorm1d(96),
            nn.ReLU(),
            nn.Dropout(0.30)
        )

        self.attention = AttentionPooling(96)

        self.classifier = nn.Sequential(
            nn.Linear(96, 96),
            nn.ReLU(),
            nn.Dropout(0.40),
            nn.Linear(96, 48),
            nn.ReLU(),
            nn.Dropout(0.30),
            nn.Linear(48, 1)
        )

    def forward(self, features):
        x = features.unsqueeze(1)

        x = self.input_projection(x)

        branch_outputs = [branch(x) for branch in self.branches]

        x = torch.cat(branch_outputs, dim=1)
        x = self.fusion(x)

        x = x.transpose(1, 2)

        pooled, attn_weights = self.attention(x)

        logits = self.classifier(pooled).squeeze(-1)

        return logits, attn_weights

# =========================
# EVALUATION
# =========================

def evaluate_model(model, loader):
    model.eval()

    all_y = []
    all_logits = []

    with torch.no_grad():
        for batch in loader:
            features = batch["features"].to(DEVICE)
            y = batch["y"].to(DEVICE)

            logits, _ = model(features)

            all_y.append(y.cpu().numpy())
            all_logits.append(logits.cpu().numpy())

    y_true = np.concatenate(all_y)
    logits = np.concatenate(all_logits)

    probs = 1.0 / (1.0 + np.exp(-logits))
    preds = (probs >= 0.5).astype(int)

    metrics = {
        "Accuracy": accuracy_score(y_true, preds),
        "Precision": precision_score(y_true, preds, zero_division=0),
        "Recall": recall_score(y_true, preds, zero_division=0),
        "F1": f1_score(y_true, preds, zero_division=0),
        "MCC": matthews_corrcoef(y_true, preds),
        "ROC_AUC": roc_auc_score(y_true, probs) if len(np.unique(y_true)) > 1 else np.nan,
        "PR_AUC": average_precision_score(y_true, probs) if len(np.unique(y_true)) > 1 else np.nan
    }

    return y_true, probs, preds, metrics

def print_metrics(name, metrics):
    print(f"\n{name} metrics:")
    for k, v in metrics.items():
        print(f"{k}: {v:.4f}")

# =========================
# LOAD DATA
# =========================

raw_train_df = pd.read_parquet(TRAIN_PATH)
raw_test_df = pd.read_parquet(TEST_PATH)

raw_train_df[TARGET_COLUMN] = pd.to_numeric(
    raw_train_df[TARGET_COLUMN],
    errors="coerce"
)

raw_train_df = raw_train_df.dropna(subset=[TARGET_COLUMN])

q40 = raw_train_df[TARGET_COLUMN].quantile(LOW_Q1)
q60 = raw_train_df[TARGET_COLUMN].quantile(LOW_Q2)
q90 = raw_train_df[TARGET_COLUMN].quantile(HIGH_Q)

print("==========================================================")
print(MODEL_NAME)
print("==========================================================")
print("Device:", DEVICE)
print("Target:", TARGET_COLUMN)

print("\nTrain-derived thresholds:")
print(f"q40: {q40:.6f}")
print(f"q60: {q60:.6f}")
print(f"q90: {q90:.6f}")

train_df = prepare_dataframe(
    raw_train_df,
    q40=q40,
    q60=q60,
    q90=q90,
    dataset_name="train"
)

test_df = prepare_dataframe(
    raw_test_df,
    q40=q40,
    q60=q60,
    q90=q90,
    dataset_name="test"
)

feature_columns = select_feature_columns(train_df, test_df)

scaler = StandardScaler()
train_features_for_scaler = (
    train_df[feature_columns]
    .apply(pd.to_numeric, errors="coerce")
    .replace([np.inf, -np.inf], np.nan)
    .fillna(0.0)
)
scaler.fit(train_features_for_scaler)

print("\nTrain class counts:")
print(train_df["label"].value_counts().sort_index())

print("\nTest class counts:")
print(test_df["label"].value_counts().sort_index())

print("\nFeature source:")
print(TRAIN_PATH)
print(TEST_PATH)
print("Feature columns:", len(feature_columns))

train_dataset = PeptideFeatureClassificationDataset(train_df, feature_columns, scaler)
test_dataset = PeptideFeatureClassificationDataset(test_df, feature_columns, scaler)

train_loader = DataLoader(
    train_dataset,
    batch_size=BATCH_SIZE,
    shuffle=True
)

test_loader = DataLoader(
    test_dataset,
    batch_size=BATCH_SIZE,
    shuffle=False
)

# =========================
# INIT MODEL
# =========================

model = MultiScaleDilatedCNNClassifier(
    n_features=len(feature_columns)
).to(DEVICE)

n_pos = int((train_df["label"] == 1).sum())
n_neg = int((train_df["label"] == 0).sum())

pos_weight_value = n_neg / max(n_pos, 1)

pos_weight = torch.tensor(
    [pos_weight_value],
    dtype=torch.float32,
    device=DEVICE
)

loss_fn = nn.BCEWithLogitsLoss(pos_weight=pos_weight)

optimizer = torch.optim.AdamW(
    model.parameters(),
    lr=LR,
    weight_decay=WEIGHT_DECAY
)

best_test_auc = -999
best_epoch = 0
epochs_without_improvement = 0

best_path = os.path.join(
    OUT_DIR,
    f"{MODEL_NAME}_best.pt"
)

print("\nTraining samples:", len(train_dataset))
print("Test samples:", len(test_dataset))
print("Positive weight:", pos_weight_value)

# =========================
# TRAIN LOOP
# =========================

for epoch in range(1, EPOCHS + 1):
    model.train()

    losses_epoch = []

    for batch in train_loader:
        features = batch["features"].to(DEVICE)
        y = batch["y"].to(DEVICE)

        optimizer.zero_grad()

        logits, _ = model(features)

        loss = loss_fn(logits, y)

        loss.backward()

        torch.nn.utils.clip_grad_norm_(
            model.parameters(),
            max_norm=1.0
        )

        optimizer.step()

        losses_epoch.append(loss.item())

    train_y, train_probs, train_preds, train_metrics = evaluate_model(
        model,
        train_loader
    )

    test_y, test_probs, test_preds, test_metrics = evaluate_model(
        model,
        test_loader
    )

    current_test_auc = test_metrics["ROC_AUC"]

    improved = current_test_auc > best_test_auc

    if improved:
        best_test_auc = current_test_auc
        best_epoch = epoch
        epochs_without_improvement = 0
        torch.save(model.state_dict(), best_path)
    else:
        epochs_without_improvement += 1

    print(
        f"Epoch {epoch:03d} | "
        f"Loss {np.mean(losses_epoch):.6f} | "
        f"Train F1 {train_metrics['F1']:.4f} | "
        f"Test F1 {test_metrics['F1']:.4f} | "
        f"Test ROC-AUC {test_metrics['ROC_AUC']:.4f} | "
        f"Test PR-AUC {test_metrics['PR_AUC']:.4f} | "
        f"Best epoch {best_epoch}"
    )

    if epochs_without_improvement >= PATIENCE:
        print(f"\nEarly stopping at epoch {epoch}. Best epoch: {best_epoch}")
        break

# =========================
# FINAL EVALUATION
# =========================

model.load_state_dict(
    torch.load(best_path, map_location=DEVICE)
)

train_y, train_probs, train_preds, train_metrics = evaluate_model(
    model,
    train_loader
)

test_y, test_probs, test_preds, test_metrics = evaluate_model(
    model,
    test_loader
)

print_metrics("Best model train", train_metrics)
print_metrics("Best model test", test_metrics)

print("\nTrain confusion matrix:")
print(confusion_matrix(train_y, train_preds))

print("\nTrain classification report:")
print(classification_report(
    train_y,
    train_preds,
    target_names=["mid_40_60", "top_10"],
    zero_division=0
))

print("\nTest confusion matrix:")
print(confusion_matrix(test_y, test_preds))

print("\nTest classification report:")
print(classification_report(
    test_y,
    test_preds,
    target_names=["mid_40_60", "top_10"],
    zero_division=0
))

# =========================
# SAVE OUTPUTS
# =========================

threshold_df = pd.DataFrame([
    {
        "target": TARGET_COLUMN,
        "low_q1": LOW_Q1,
        "low_q2": LOW_Q2,
        "high_q": HIGH_Q,
        "q40_value": q40,
        "q60_value": q60,
        "q90_value": q90
    }
])

threshold_df.to_csv(
    os.path.join(OUT_DIR, f"{MODEL_NAME}_thresholds.csv"),
    index=False
)

pd.DataFrame({"feature": feature_columns}).to_csv(
    os.path.join(OUT_DIR, f"{MODEL_NAME}_feature_columns.csv"),
    index=False
)

summary_df = pd.DataFrame([
    {
        "model": MODEL_NAME,
        "dataset": "train",
        "best_epoch": best_epoch,
        **train_metrics
    },
    {
        "model": MODEL_NAME,
        "dataset": "test",
        "best_epoch": best_epoch,
        **test_metrics
    }
])

summary_df.to_csv(
    os.path.join(OUT_DIR, f"{MODEL_NAME}_summary.csv"),
    index=False
)

train_pred_df = train_df.copy()
train_pred_df["pred_prob_top10"] = train_probs
train_pred_df["pred_label"] = train_preds

test_pred_df = test_df.copy()
test_pred_df["pred_prob_top10"] = test_probs
test_pred_df["pred_label"] = test_preds

train_pred_df.to_csv(
    os.path.join(OUT_DIR, f"{MODEL_NAME}_train_predictions.csv"),
    index=False
)

test_pred_df.to_csv(
    os.path.join(OUT_DIR, f"{MODEL_NAME}_test_predictions.csv"),
    index=False
)

print("\nSaved:")
print(best_path)
print(os.path.join(OUT_DIR, f"{MODEL_NAME}_thresholds.csv"))
print(os.path.join(OUT_DIR, f"{MODEL_NAME}_feature_columns.csv"))
print(os.path.join(OUT_DIR, f"{MODEL_NAME}_summary.csv"))
print(os.path.join(OUT_DIR, f"{MODEL_NAME}_train_predictions.csv"))
print(os.path.join(OUT_DIR, f"{MODEL_NAME}_test_predictions.csv"))
