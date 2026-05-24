"""Predictive opportunity modeling for agroexport market intelligence.

This module complements the descriptive clustering stage with a supervised,
academically-defensible formulation:

Predict whether a market (partner_iso3, hs6) will become an attractive export
opportunity in the following year, using only current-year information.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import (
    ConfusionMatrixDisplay,
    average_precision_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_recall_curve,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


LOGGER = logging.getLogger(__name__)

PROJECT_ROOT = Path(r"C:\Users\Diego Larrea\OneDrive\Desktop\Proyecto_Inteligencia_Mercados_Agroexportacion")
ANALYTIC_PATH = PROJECT_ROOT / "data" / "processed" / "analytic_base.csv"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

SUPERVISED_BASE_PATH = PROCESSED_DIR / "predictive_supervised_base.csv"
MODEL_COMPARISON_PATH = OUTPUTS_DIR / "predictive_model_comparison.csv"
TEST_PREDICTIONS_PATH = OUTPUTS_DIR / "predictive_test_predictions.csv"
TOP_2024_PATH = OUTPUTS_DIR / "predictive_top_markets_2024.csv"
APPROACH_SUMMARY_PATH = OUTPUTS_DIR / "predictive_approach_summary.csv"
CONFUSION_MATRIX_PATH = OUTPUTS_DIR / "predictive_confusion_matrix.png"
PR_CURVE_PATH = OUTPUTS_DIR / "predictive_precision_recall_curve.png"
FEATURE_IMPORTANCE_PATH = OUTPUTS_DIR / "predictive_feature_importance.png"


@dataclass
class PredictiveConfig:
    target_rank_threshold: float = 0.75
    target_presence_gap_threshold: float = 0.90
    test_year: int = 2023
    top_n_current_markets: int = 50


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


def load_analytic_base() -> pd.DataFrame:
    if not ANALYTIC_PATH.exists():
        raise FileNotFoundError(f"Analytic base not found: {ANALYTIC_PATH}")

    df = pd.read_csv(ANALYTIC_PATH, dtype={"hs6": str})
    df["hs6"] = df["hs6"].astype(str).str.zfill(6)
    df["partner_iso3"] = df["partner_iso3"].astype(str).str.upper().str.strip()
    df["reporter_iso3"] = df["reporter_iso3"].astype(str).str.upper().str.strip()
    df = df.sort_values(["partner_iso3", "hs6", "year"]).reset_index(drop=True)
    return df


def build_supervised_dataset(df: pd.DataFrame, config: PredictiveConfig) -> pd.DataFrame:
    future = df[
        [
            "partner_iso3",
            "hs6",
            "year",
            "import_value_usd",
            "presence_gap",
            "ecuador_share",
        ]
    ].copy()
    future["year"] = future["year"] - 1
    future = future.rename(
        columns={
            "import_value_usd": "future_import_value_usd",
            "presence_gap": "future_presence_gap",
            "ecuador_share": "future_ecuador_share",
        }
    )

    base = df.merge(future, on=["partner_iso3", "hs6", "year"], how="left")
    base["log_import_value_usd"] = np.log1p(base["import_value_usd"])
    base["nonzero_ecuador_presence"] = (base["ecuador_share"].fillna(0) > 0).astype(int)

    labeled = base[base["future_import_value_usd"].notna()].copy()
    labeled["future_import_pct_rank"] = labeled.groupby(["year", "hs6"])["future_import_value_usd"].rank(pct=True)
    labeled["target_market_attractive_t1"] = (
        (labeled["future_import_pct_rank"] >= config.target_rank_threshold)
        & (labeled["future_presence_gap"] >= config.target_presence_gap_threshold)
    ).astype(int)

    SUPERVISED_BASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    labeled.to_csv(SUPERVISED_BASE_PATH, index=False, encoding="utf-8-sig")
    LOGGER.info("Saved supervised base -> %s | rows=%s", SUPERVISED_BASE_PATH, len(labeled))
    return labeled


def build_approach_summary(df: pd.DataFrame, config: PredictiveConfig) -> pd.DataFrame:
    rows = [
        {
            "approach_name": "Regresion directa de import_value_usd",
            "target_type": "regression",
            "target_variable": "import_value_usd",
            "business_fit": "medio-bajo",
            "main_reason": (
                "Predice tamano de mercado, pero no diferencia entre mercados ya consolidados "
                "para Ecuador y oportunidades nuevas."
            ),
            "recommended_metric": "R2 / MAE / RMSE",
        },
        {
            "approach_name": "Regresion de demanda futura log-transformada",
            "target_type": "regression",
            "target_variable": "log1p(import_value_usd_t+1)",
            "business_fit": "medio-alto",
            "main_reason": (
                "Mejora la estabilidad estadistica y anticipa demanda futura, pero sigue sin "
                "traducir directamente la nocion de oportunidad exportadora."
            ),
            "recommended_metric": "R2_log / MAE_log / RMSE_log",
        },
        {
            "approach_name": "Clasificacion de mercado atractivo futuro",
            "target_type": "classification",
            "target_variable": (
                f"1 si import_value_usd_t+1 esta en percentil >= {config.target_rank_threshold:.2f} "
                f"del HS6 y presence_gap_t+1 >= {config.target_presence_gap_threshold:.2f}"
            ),
            "business_fit": "alto",
            "main_reason": (
                "Representa directamente el problema de negocio: mercados con alta demanda futura "
                "y baja presencia relativa de Ecuador."
            ),
            "recommended_metric": "Average Precision / ROC AUC / F1 / Recall",
        },
        {
            "approach_name": "Scoring predictivo de oportunidad",
            "target_type": "scoring",
            "target_variable": "Probabilidad predicha de mercado atractivo futuro",
            "business_fit": "alto",
            "main_reason": (
                "Convierte la clasificacion en un ranking de priorizacion, util para toma de "
                "decisiones y compatible con dashboards."
            ),
            "recommended_metric": "Average Precision / ranking quality",
        },
    ]
    out = pd.DataFrame(rows)
    out.to_csv(APPROACH_SUMMARY_PATH, index=False, encoding="utf-8-sig")
    return out


def evaluate_regression_benchmark(base: pd.DataFrame) -> pd.DataFrame:
    train_mask = base["year"] < 2023
    test_mask = base["year"] == 2023

    feature_cols = [
        "partner_iso3",
        "hs6",
        "year",
        "log_import_value_usd",
        "ecuador_share",
        "oferta_ec_tm",
        "presence_gap",
        "demand_supply_gap",
        "hhi_importadores_hs6",
    ]
    numeric_cols = [
        "year",
        "log_import_value_usd",
        "ecuador_share",
        "oferta_ec_tm",
        "presence_gap",
        "demand_supply_gap",
        "hhi_importadores_hs6",
    ]
    categorical_cols = ["partner_iso3", "hs6"]

    X_train = base.loc[train_mask, feature_cols]
    X_test = base.loc[test_mask, feature_cols]
    y_train = np.log1p(base.loc[train_mask, "future_import_value_usd"])
    y_test = np.log1p(base.loc[test_mask, "future_import_value_usd"])

    preprocessor = ColumnTransformer(
        transformers=[
            (
                "num",
                Pipeline(
                    steps=[
                        ("imputer", SimpleImputer(strategy="median")),
                        ("scaler", StandardScaler()),
                    ]
                ),
                numeric_cols,
            ),
            (
                "cat",
                Pipeline(
                    steps=[
                        ("imputer", SimpleImputer(strategy="most_frequent")),
                        ("onehot", OneHotEncoder(handle_unknown="ignore")),
                    ]
                ),
                categorical_cols,
            ),
        ]
    )

    models = {
        "ridge_regression_log_future_demand": Ridge(alpha=1.0),
        "random_forest_regression_log_future_demand": RandomForestRegressor(
            n_estimators=400,
            min_samples_leaf=3,
            random_state=42,
            n_jobs=-1,
        ),
    }

    rows = []
    for model_name, model in models.items():
        pipe = Pipeline([("preprocessor", preprocessor), ("model", model)])
        pipe.fit(X_train, y_train)
        pred = pipe.predict(X_test)
        rows.append(
            {
                "approach_name": model_name,
                "task_type": "regression",
                "r2_log": r2_score(y_test, pred),
                "mae_log": mean_absolute_error(y_test, pred),
                "rmse_log": mean_squared_error(y_test, pred) ** 0.5,
            }
        )

    return pd.DataFrame(rows)


def train_classification_models(base: pd.DataFrame, config: PredictiveConfig) -> tuple[pd.DataFrame, Pipeline, pd.DataFrame]:
    train_mask = base["year"] < config.test_year
    test_mask = base["year"] == config.test_year

    feature_cols = [
        "partner_iso3",
        "hs6",
        "year",
        "log_import_value_usd",
        "ecuador_share",
        "oferta_ec_tm",
        "presence_gap",
        "demand_supply_gap",
        "hhi_importadores_hs6",
        "nonzero_ecuador_presence",
    ]
    numeric_cols = [
        "year",
        "log_import_value_usd",
        "ecuador_share",
        "oferta_ec_tm",
        "presence_gap",
        "demand_supply_gap",
        "hhi_importadores_hs6",
        "nonzero_ecuador_presence",
    ]
    categorical_cols = ["partner_iso3", "hs6"]

    target_col = "target_market_attractive_t1"
    X_train = base.loc[train_mask, feature_cols]
    X_test = base.loc[test_mask, feature_cols]
    y_train = base.loc[train_mask, target_col]
    y_test = base.loc[test_mask, target_col]

    preprocessor = ColumnTransformer(
        transformers=[
            (
                "num",
                Pipeline(
                    steps=[
                        ("imputer", SimpleImputer(strategy="median")),
                        ("scaler", StandardScaler()),
                    ]
                ),
                numeric_cols,
            ),
            (
                "cat",
                Pipeline(
                    steps=[
                        ("imputer", SimpleImputer(strategy="most_frequent")),
                        ("onehot", OneHotEncoder(handle_unknown="ignore")),
                    ]
                ),
                categorical_cols,
            ),
        ]
    )

    models = {
        "logistic_regression_market_attractive_t1": LogisticRegression(
            max_iter=2000,
            class_weight="balanced",
        ),
        "random_forest_market_attractive_t1": RandomForestClassifier(
            n_estimators=500,
            min_samples_leaf=3,
            class_weight="balanced_subsample",
            random_state=42,
            n_jobs=-1,
        ),
    }

    comparison_rows = []
    best_pipeline = None
    best_score = -np.inf
    best_predictions = None

    for model_name, model in models.items():
        pipe = Pipeline([("preprocessor", preprocessor), ("model", model)])
        pipe.fit(X_train, y_train)
        y_proba = pipe.predict_proba(X_test)[:, 1]
        y_pred = (y_proba >= 0.5).astype(int)

        row = {
            "approach_name": model_name,
            "task_type": "classification",
            "test_year": config.test_year,
            "positive_rate_train": float(y_train.mean()),
            "positive_rate_test": float(y_test.mean()),
            "roc_auc": roc_auc_score(y_test, y_proba),
            "average_precision": average_precision_score(y_test, y_proba),
            "f1": f1_score(y_test, y_pred),
            "precision": precision_score(y_test, y_pred),
            "recall": recall_score(y_test, y_pred),
            "balanced_accuracy": balanced_accuracy_score(y_test, y_pred),
        }
        comparison_rows.append(row)

        if row["average_precision"] > best_score:
            best_score = row["average_precision"]
            best_pipeline = pipe
            test_predictions = base.loc[test_mask, ["partner_iso3", "hs6", "year", "import_value_usd", "ecuador_share"]].copy()
            test_predictions["y_true"] = y_test.values
            test_predictions["y_pred"] = y_pred
            test_predictions["y_proba"] = y_proba
            best_predictions = test_predictions

    comparison_df = pd.DataFrame(comparison_rows).sort_values(
        ["average_precision", "roc_auc", "f1"], ascending=False
    )
    return comparison_df, best_pipeline, best_predictions


def save_evaluation_plots(
    y_true: pd.Series,
    y_pred: pd.Series,
    y_proba: pd.Series,
    model_pipeline: Pipeline,
    X_test: pd.DataFrame,
) -> None:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

    cm = confusion_matrix(y_true, y_pred)
    disp = ConfusionMatrixDisplay(confusion_matrix=cm)
    fig, ax = plt.subplots(figsize=(6, 5))
    disp.plot(ax=ax, colorbar=False)
    ax.set_title("Matriz de confusion - mercado atractivo futuro")
    fig.savefig(CONFUSION_MATRIX_PATH, dpi=200, bbox_inches="tight")
    plt.close(fig)

    precision, recall, _ = precision_recall_curve(y_true, y_proba)
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.plot(recall, precision, color="#0B3C5D", linewidth=2)
    ax.set_xlabel("Recall")
    ax.set_ylabel("Precision")
    ax.set_title("Curva Precision-Recall")
    ax.grid(True, alpha=0.3)
    fig.savefig(PR_CURVE_PATH, dpi=200, bbox_inches="tight")
    plt.close(fig)

    perm = permutation_importance(
        model_pipeline,
        X_test,
        y_true,
        n_repeats=10,
        random_state=42,
        scoring="average_precision",
        n_jobs=-1,
    )
    importance_df = pd.DataFrame(
        {
            "feature": X_test.columns,
            "importance_mean": perm.importances_mean,
            "importance_std": perm.importances_std,
        }
    ).sort_values("importance_mean", ascending=False)

    fig, ax = plt.subplots(figsize=(9, 5))
    top_imp = importance_df.head(10).sort_values("importance_mean", ascending=True)
    ax.barh(top_imp["feature"], top_imp["importance_mean"], color="#2F7FB3")
    ax.set_title("Importancia por permutacion (top 10)")
    ax.set_xlabel("Caida promedio en Average Precision")
    fig.savefig(FEATURE_IMPORTANCE_PATH, dpi=200, bbox_inches="tight")
    plt.close(fig)


def fit_full_model_and_score_current_year(
    base: pd.DataFrame,
    chosen_model_name: str,
    config: PredictiveConfig,
) -> pd.DataFrame:
    feature_cols = [
        "partner_iso3",
        "hs6",
        "year",
        "log_import_value_usd",
        "ecuador_share",
        "oferta_ec_tm",
        "presence_gap",
        "demand_supply_gap",
        "hhi_importadores_hs6",
        "nonzero_ecuador_presence",
    ]
    numeric_cols = [
        "year",
        "log_import_value_usd",
        "ecuador_share",
        "oferta_ec_tm",
        "presence_gap",
        "demand_supply_gap",
        "hhi_importadores_hs6",
        "nonzero_ecuador_presence",
    ]
    categorical_cols = ["partner_iso3", "hs6"]

    preprocessor = ColumnTransformer(
        transformers=[
            (
                "num",
                Pipeline(
                    steps=[
                        ("imputer", SimpleImputer(strategy="median")),
                        ("scaler", StandardScaler()),
                    ]
                ),
                numeric_cols,
            ),
            (
                "cat",
                Pipeline(
                    steps=[
                        ("imputer", SimpleImputer(strategy="most_frequent")),
                        ("onehot", OneHotEncoder(handle_unknown="ignore")),
                    ]
                ),
                categorical_cols,
            ),
        ]
    )

    if chosen_model_name == "logistic_regression_market_attractive_t1":
        model = LogisticRegression(max_iter=2000, class_weight="balanced")
    else:
        model = RandomForestClassifier(
            n_estimators=500,
            min_samples_leaf=3,
            class_weight="balanced_subsample",
            random_state=42,
            n_jobs=-1,
        )

    train_df = base.copy()
    X_train = train_df[feature_cols]
    y_train = train_df["target_market_attractive_t1"]

    pipeline = Pipeline([("preprocessor", preprocessor), ("model", model)])
    pipeline.fit(X_train, y_train)

    current_df = load_analytic_base()
    current_df["log_import_value_usd"] = np.log1p(current_df["import_value_usd"])
    current_df["nonzero_ecuador_presence"] = (current_df["ecuador_share"].fillna(0) > 0).astype(int)

    current_year = int(current_df["year"].max())
    current_year_df = current_df[current_df["year"] == current_year].copy()
    X_current = current_year_df[feature_cols]
    current_year_df["predicted_opportunity_proba"] = pipeline.predict_proba(X_current)[:, 1]
    current_year_df["predicted_opportunity_label"] = (
        current_year_df["predicted_opportunity_proba"] >= 0.5
    ).astype(int)

    current_year_df = current_year_df.sort_values(
        ["predicted_opportunity_proba", "import_value_usd"], ascending=[False, False]
    )
    current_year_df.head(config.top_n_current_markets).to_csv(
        TOP_2024_PATH,
        index=False,
        encoding="utf-8-sig",
    )
    return current_year_df


def main() -> None:
    setup_logging()
    config = PredictiveConfig()

    LOGGER.info("Loading analytic_base.csv")
    analytic = load_analytic_base()
    LOGGER.info("Analytic base shape: %s", analytic.shape)

    LOGGER.info("Building supervised dataset")
    supervised = build_supervised_dataset(analytic, config)

    LOGGER.info("Writing approach summary")
    build_approach_summary(supervised, config)

    LOGGER.info("Evaluating regression benchmark")
    regression_df = evaluate_regression_benchmark(supervised)

    LOGGER.info("Training classification models")
    classification_df, best_pipeline, best_predictions = train_classification_models(supervised, config)

    comparison_df = pd.concat([regression_df, classification_df], ignore_index=True, sort=False)
    comparison_df.to_csv(MODEL_COMPARISON_PATH, index=False, encoding="utf-8-sig")

    best_model_name = classification_df.iloc[0]["approach_name"]
    LOGGER.info("Selected model: %s", best_model_name)

    best_predictions = best_predictions.sort_values("y_proba", ascending=False).reset_index(drop=True)
    best_predictions.to_csv(TEST_PREDICTIONS_PATH, index=False, encoding="utf-8-sig")

    test_mask = supervised["year"] == config.test_year
    X_test = supervised.loc[
        test_mask,
        [
            "partner_iso3",
            "hs6",
            "year",
            "log_import_value_usd",
            "ecuador_share",
            "oferta_ec_tm",
            "presence_gap",
            "demand_supply_gap",
            "hhi_importadores_hs6",
            "nonzero_ecuador_presence",
        ],
    ]
    y_true = best_predictions["y_true"]
    y_pred = best_predictions["y_pred"]
    y_proba = best_predictions["y_proba"]
    save_evaluation_plots(y_true, y_pred, y_proba, best_pipeline, X_test)

    LOGGER.info("Scoring current markets for prospective opportunity ranking")
    current_scored = fit_full_model_and_score_current_year(
        supervised,
        chosen_model_name=best_model_name,
        config=config,
    )

    report = classification_report(y_true, y_pred, digits=3)
    report_path = OUTPUTS_DIR / "predictive_classification_report.txt"
    report_path.write_text(report, encoding="utf-8")

    LOGGER.info("Saved model comparison -> %s", MODEL_COMPARISON_PATH)
    LOGGER.info("Saved test predictions -> %s", TEST_PREDICTIONS_PATH)
    LOGGER.info("Saved current market ranking -> %s", TOP_2024_PATH)
    LOGGER.info("Saved confusion matrix -> %s", CONFUSION_MATRIX_PATH)
    LOGGER.info("Saved precision-recall curve -> %s", PR_CURVE_PATH)
    LOGGER.info("Saved feature importance -> %s", FEATURE_IMPORTANCE_PATH)
    LOGGER.info("Current scored rows for %s: %s", int(current_scored['year'].max()), len(current_scored))


if __name__ == "__main__":
    main()
