"""Predictive opportunity modeling for agroexport market intelligence.

This module complements the descriptive clustering stage with a supervised,
academically-defensible formulation:

Target principal (desde la revision de noviembre 2026):
    target_ecuador_share_gain_t1 = 1 si la cuota de Ecuador en el mercado
    (partner_iso3, hs6) sube mas de `share_gain_threshold` entre t y t+1,
    evaluado solo en mercados con importaciones >= `min_market_size_usd` en t.

Target de referencia (formulacion original):
    target_market_attractive_t1 = 1 si las importaciones en t+1 estan en el
    top 25% del HS6 y la presencia de Ecuador en t+1 es baja.

El target original es casi persistente: el 94% de los positivos de t+1 ya
estaban en el top 25% en t, por lo que una regla sin modelo ("ordenar por
importaciones actuales") ya alcanza un ROC AUC ~0,95. Por eso cada target se
reporta siempre junto a su regla ingenua (baseline), para medir cuanto aporta
el modelo de verdad.

Todas las variables explicativas usan informacion disponible en t.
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

PROJECT_ROOT = Path(__file__).resolve().parents[1]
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
BACKTEST_PATH = OUTPUTS_DIR / "predictive_backtest_by_year.csv"
BACKTEST_SUMMARY_PATH = OUTPUTS_DIR / "predictive_backtest_summary.csv"


PRIMARY_TARGET = "target_ecuador_share_gain_t1"
REFERENCE_TARGET = "target_market_attractive_t1"

FEATURE_COLS = [
    "partner_iso3",
    "hs6",
    "year",
    "log_import_value_usd",
    "import_log_growth_1y",
    "ecuador_share",
    "ecuador_share_change_1y",
    "oferta_ec_tm",
    "presence_gap",
    "demand_supply_gap",
    "hhi_importadores_hs6",
    "nonzero_ecuador_presence",
]
CATEGORICAL_COLS = ["partner_iso3", "hs6"]
NUMERIC_COLS = [c for c in FEATURE_COLS if c not in CATEGORICAL_COLS]


@dataclass
class PredictiveConfig:
    target_rank_threshold: float = 0.75
    target_presence_gap_threshold: float = 0.90
    share_gain_threshold: float = 0.001  # 0,1 puntos porcentuales de cuota
    min_market_size_usd: float = 1_000_000
    test_year: int = 2023
    backtest_years: tuple = (2019, 2020, 2021, 2022, 2023)
    top_n_current_markets: int = 50


TARGET_LABELS = {
    PRIMARY_TARGET: "Ecuador gana cuota en t+1",
    REFERENCE_TARGET: "Mercado grande y poco atendido en t+1 (referencia)",
}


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


def add_model_features(df: pd.DataFrame) -> pd.DataFrame:
    """Variables explicativas calculadas solo con informacion de t y t-1."""
    out = df.sort_values(["partner_iso3", "hs6", "year"]).copy()
    grouped = out.groupby(["partner_iso3", "hs6"], dropna=False)
    out["log_import_value_usd"] = np.log1p(out["import_value_usd"])
    out["import_log_growth_1y"] = out["log_import_value_usd"] - grouped["log_import_value_usd"].shift(1)
    share = out["ecuador_share"].fillna(0)
    out["ecuador_share_change_1y"] = share - share.groupby([out["partner_iso3"], out["hs6"]]).shift(1)
    out["nonzero_ecuador_presence"] = (share > 0).astype(int)
    return out.reset_index(drop=True)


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

    base = add_model_features(df)
    base = base.merge(future, on=["partner_iso3", "hs6", "year"], how="left")

    labeled = base[base["future_import_value_usd"].notna()].copy()

    # Target de referencia (formulacion original).
    labeled["future_import_pct_rank"] = labeled.groupby(["year", "hs6"])["future_import_value_usd"].rank(pct=True)
    labeled[REFERENCE_TARGET] = (
        (labeled["future_import_pct_rank"] >= config.target_rank_threshold)
        & (labeled["future_presence_gap"] >= config.target_presence_gap_threshold)
    ).astype(int)

    # Target principal: Ecuador gana cuota en t+1 (solo mercados con tamano minimo).
    share_now = labeled["ecuador_share"].fillna(0)
    share_next = labeled["future_ecuador_share"].fillna(0)
    labeled["ecuador_share_change_t1"] = share_next - share_now
    eligible = labeled["import_value_usd"] >= config.min_market_size_usd
    labeled[PRIMARY_TARGET] = np.where(
        eligible,
        (labeled["ecuador_share_change_t1"] > config.share_gain_threshold).astype(float),
        np.nan,
    )

    SUPERVISED_BASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    labeled.to_csv(SUPERVISED_BASE_PATH, index=False, encoding="utf-8-sig")
    LOGGER.info("Saved supervised base -> %s | rows=%s", SUPERVISED_BASE_PATH, len(labeled))
    return labeled


def naive_baseline_score(df: pd.DataFrame, target_col: str, config: PredictiveConfig) -> pd.Series:
    """Regla sin modelo contra la que se compara cada target.

    - Referencia: percentil actual de importaciones dentro del HS6, solo si la
      presencia de Ecuador ya es baja (persistencia del tamano de mercado).
    - Principal: cuota actual de Ecuador (donde ya esta, tiende a crecer).
    """
    if target_col == REFERENCE_TARGET:
        current_rank = df.groupby(["year", "hs6"])["import_value_usd"].rank(pct=True)
        return current_rank * (df["presence_gap"] >= config.target_presence_gap_threshold)
    if target_col == PRIMARY_TARGET:
        return df["ecuador_share"].fillna(0)
    raise ValueError(f"Target sin baseline definido: {target_col}")


def build_approach_summary(df: pd.DataFrame, config: PredictiveConfig) -> pd.DataFrame:
    rows = [
        {
            "approach_name": "Regresion de demanda futura log-transformada",
            "target_type": "regression",
            "target_variable": "log1p(import_value_usd_t+1)",
            "business_fit": "medio",
            "main_reason": (
                "R2 alto pero explicado casi por completo por la persistencia del tamano "
                "de mercado; no identifica oportunidades nuevas."
            ),
            "recommended_metric": "R2_log / MAE_log / RMSE_log",
        },
        {
            "approach_name": "Clasificacion: Ecuador gana cuota en t+1 (principal)",
            "target_type": "classification",
            "target_variable": (
                f"1 si la cuota de Ecuador sube > {config.share_gain_threshold * 100:.1f} pp entre t y t+1, "
                f"en mercados con importaciones >= {config.min_market_size_usd:,.0f} USD"
            ),
            "business_fit": "alto",
            "main_reason": (
                "Mide traccion comercial real de Ecuador en el mercado, que es lo que define un nicho "
                "aprovechable; no es una variable persistente de un anio a otro."
            ),
            "recommended_metric": "Average Precision y ROC AUC frente a la regla ingenua",
        },
        {
            "approach_name": "Clasificacion: mercado grande y poco atendido en t+1 (referencia)",
            "target_type": "classification",
            "target_variable": (
                f"1 si import_value_usd_t+1 esta en percentil >= {config.target_rank_threshold:.2f} "
                f"del HS6 y presence_gap_t+1 >= {config.target_presence_gap_threshold:.2f}"
            ),
            "business_fit": "medio",
            "main_reason": (
                "Casi persistente: el ranking actual de importaciones ya lo predice con ROC AUC ~0,95. "
                "Se conserva como referencia y siempre se reporta junto a esa regla ingenua."
            ),
            "recommended_metric": "Mejora sobre la regla ingenua (delta AUC / delta AP)",
        },
        {
            "approach_name": "Scoring predictivo de oportunidad",
            "target_type": "scoring",
            "target_variable": "Probabilidad predicha de que Ecuador gane cuota en t+1",
            "business_fit": "alto",
            "main_reason": "Convierte la clasificacion principal en un ranking de priorizacion para dashboards.",
            "recommended_metric": "Average Precision / ranking quality",
        },
    ]
    out = pd.DataFrame(rows)
    out.to_csv(APPROACH_SUMMARY_PATH, index=False, encoding="utf-8-sig")
    return out


def build_preprocessor() -> ColumnTransformer:
    return ColumnTransformer(
        transformers=[
            (
                "num",
                Pipeline(
                    steps=[
                        ("imputer", SimpleImputer(strategy="median")),
                        ("scaler", StandardScaler()),
                    ]
                ),
                NUMERIC_COLS,
            ),
            (
                "cat",
                Pipeline(
                    steps=[
                        ("imputer", SimpleImputer(strategy="most_frequent")),
                        ("onehot", OneHotEncoder(handle_unknown="ignore")),
                    ]
                ),
                CATEGORICAL_COLS,
            ),
        ]
    )


def build_classifier(model_kind: str):
    if model_kind == "logistic_regression":
        return LogisticRegression(max_iter=2000, class_weight="balanced")
    if model_kind == "random_forest":
        return RandomForestClassifier(
            n_estimators=500,
            min_samples_leaf=3,
            class_weight="balanced_subsample",
            random_state=42,
            n_jobs=-1,
        )
    raise ValueError(f"Modelo desconocido: {model_kind}")


def evaluate_regression_benchmark(base: pd.DataFrame, config: PredictiveConfig) -> pd.DataFrame:
    train_mask = base["year"] < config.test_year
    test_mask = base["year"] == config.test_year

    X_train = base.loc[train_mask, FEATURE_COLS]
    X_test = base.loc[test_mask, FEATURE_COLS]
    y_train = np.log1p(base.loc[train_mask, "future_import_value_usd"])
    y_test = np.log1p(base.loc[test_mask, "future_import_value_usd"])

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
        pipe = Pipeline([("preprocessor", build_preprocessor()), ("model", model)])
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

    # Baseline ingenuo: la demanda de t+1 es igual a la de t.
    naive_pred = base.loc[test_mask, "log_import_value_usd"]
    rows.append(
        {
            "approach_name": "naive_persistence_log_future_demand",
            "task_type": "regression_baseline",
            "r2_log": r2_score(y_test, naive_pred),
            "mae_log": mean_absolute_error(y_test, naive_pred),
            "rmse_log": mean_squared_error(y_test, naive_pred) ** 0.5,
        }
    )
    return pd.DataFrame(rows)


def _classification_row(name: str, task_type: str, target_col: str, y_train, y_test, y_proba, y_pred=None) -> dict:
    row = {
        "approach_name": name,
        "task_type": task_type,
        "target": target_col,
        "test_year": None,
        "n_test": int(len(y_test)),
        "positive_rate_train": float(np.mean(y_train)),
        "positive_rate_test": float(np.mean(y_test)),
        "roc_auc": roc_auc_score(y_test, y_proba),
        "average_precision": average_precision_score(y_test, y_proba),
    }
    if y_pred is not None:
        row.update(
            {
                "f1": f1_score(y_test, y_pred),
                "precision": precision_score(y_test, y_pred, zero_division=0),
                "recall": recall_score(y_test, y_pred),
                "balanced_accuracy": balanced_accuracy_score(y_test, y_pred),
            }
        )
    return row


def labeled_rows(base: pd.DataFrame, target_col: str) -> pd.DataFrame:
    return base[base[target_col].notna()].copy()


def train_classification_models(
    base: pd.DataFrame,
    config: PredictiveConfig,
    target_col: str = PRIMARY_TARGET,
) -> tuple[pd.DataFrame, Pipeline, pd.DataFrame]:
    data = labeled_rows(base, target_col)
    train_mask = data["year"] < config.test_year
    test_mask = data["year"] == config.test_year

    X_train = data.loc[train_mask, FEATURE_COLS]
    X_test = data.loc[test_mask, FEATURE_COLS]
    y_train = data.loc[train_mask, target_col].astype(int)
    y_test = data.loc[test_mask, target_col].astype(int)

    comparison_rows = []
    naive = naive_baseline_score(data, target_col, config).loc[test_mask]
    comparison_rows.append(
        _classification_row(f"naive_baseline__{target_col}", "classification_baseline", target_col, y_train, y_test, naive)
    )

    best_pipeline = None
    best_score = -np.inf
    best_predictions = None

    for model_kind in ["logistic_regression", "random_forest"]:
        pipe = Pipeline([("preprocessor", build_preprocessor()), ("model", build_classifier(model_kind))])
        pipe.fit(X_train, y_train)
        y_proba = pipe.predict_proba(X_test)[:, 1]
        y_pred = (y_proba >= 0.5).astype(int)
        name = f"{model_kind}__{target_col}"
        row = _classification_row(name, "classification", target_col, y_train, y_test, y_proba, y_pred)
        comparison_rows.append(row)

        if row["average_precision"] > best_score:
            best_score = row["average_precision"]
            best_pipeline = pipe
            test_predictions = data.loc[
                test_mask, ["partner_iso3", "hs6", "year", "import_value_usd", "ecuador_share"]
            ].copy()
            test_predictions["target"] = target_col
            test_predictions["y_true"] = y_test.values
            test_predictions["y_pred"] = y_pred
            test_predictions["y_proba"] = y_proba
            test_predictions["naive_score"] = naive.values
            best_predictions = test_predictions

    comparison_df = pd.DataFrame(comparison_rows)
    comparison_df["test_year"] = config.test_year
    baseline = comparison_df.iloc[0]
    comparison_df["delta_roc_auc_vs_naive"] = comparison_df["roc_auc"] - baseline["roc_auc"]
    comparison_df["delta_ap_vs_naive"] = comparison_df["average_precision"] - baseline["average_precision"]
    models_only = comparison_df[comparison_df["task_type"] == "classification"].sort_values(
        ["average_precision", "roc_auc"], ascending=False
    )
    comparison_df = pd.concat([comparison_df.iloc[[0]], models_only], ignore_index=True)
    return comparison_df, best_pipeline, best_predictions


def rolling_backtest(base: pd.DataFrame, config: PredictiveConfig, target_col: str) -> pd.DataFrame:
    """Validacion temporal con origen movil: para cada anio de prueba t se
    entrena solo con anios < t. Evita depender de un unico anio de prueba."""
    rows = []
    for test_year in config.backtest_years:
        year_config = PredictiveConfig(**{**config.__dict__, "test_year": test_year})
        data = labeled_rows(base, target_col)
        if data.loc[data["year"] < test_year, target_col].nunique() < 2:
            continue
        if data.loc[data["year"] == test_year, target_col].nunique() < 2:
            continue
        comparison, _, _ = train_classification_models(base, year_config, target_col)
        rows.append(comparison)
    out = pd.concat(rows, ignore_index=True)
    out["model"] = out["approach_name"].str.split("__").str[0]
    return out


def summarize_backtest(backtest: pd.DataFrame) -> pd.DataFrame:
    return (
        backtest.groupby(["target", "model"], as_index=False)
        .agg(
            n_test_years=("test_year", "nunique"),
            roc_auc_mean=("roc_auc", "mean"),
            roc_auc_min=("roc_auc", "min"),
            roc_auc_max=("roc_auc", "max"),
            average_precision_mean=("average_precision", "mean"),
            delta_roc_auc_vs_naive_mean=("delta_roc_auc_vs_naive", "mean"),
            delta_ap_vs_naive_mean=("delta_ap_vs_naive", "mean"),
            positive_rate_test_mean=("positive_rate_test", "mean"),
        )
        .sort_values(["target", "average_precision_mean"], ascending=[True, False])
    )


def save_evaluation_plots(
    y_true: pd.Series,
    y_pred: pd.Series,
    y_proba: pd.Series,
    model_pipeline: Pipeline,
    X_test: pd.DataFrame,
    title_suffix: str = "",
) -> None:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

    cm = confusion_matrix(y_true, y_pred)
    disp = ConfusionMatrixDisplay(confusion_matrix=cm)
    fig, ax = plt.subplots(figsize=(6, 5))
    disp.plot(ax=ax, colorbar=False)
    ax.set_title(f"Matriz de confusion - {title_suffix}".strip(" -"))
    fig.savefig(CONFUSION_MATRIX_PATH, dpi=200, bbox_inches="tight")
    plt.close(fig)

    precision, recall, _ = precision_recall_curve(y_true, y_proba)
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.plot(recall, precision, color="#0B3C5D", linewidth=2, label="Modelo")
    ax.axhline(float(np.mean(y_true)), color="grey", linestyle="--", label="Tasa base")
    ax.set_xlabel("Recall")
    ax.set_ylabel("Precision")
    ax.set_title(f"Curva Precision-Recall - {title_suffix}".strip(" -"))
    ax.legend()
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


def fit_full_model(base: pd.DataFrame, model_kind: str, target_col: str = PRIMARY_TARGET) -> Pipeline:
    data = labeled_rows(base, target_col)
    pipeline = Pipeline([("preprocessor", build_preprocessor()), ("model", build_classifier(model_kind))])
    pipeline.fit(data[FEATURE_COLS], data[target_col].astype(int))
    return pipeline


def score_current_year(pipeline: Pipeline, config: PredictiveConfig) -> pd.DataFrame:
    """Puntua el anio mas reciente, solo mercados con el tamano minimo del target."""
    current_df = add_model_features(load_analytic_base())
    current_year = int(current_df["year"].max())
    current_year_df = current_df[
        (current_df["year"] == current_year) & (current_df["import_value_usd"] >= config.min_market_size_usd)
    ].copy()
    current_year_df["predicted_opportunity_proba"] = pipeline.predict_proba(current_year_df[FEATURE_COLS])[:, 1]
    current_year_df["predicted_opportunity_label"] = (
        current_year_df["predicted_opportunity_proba"] >= 0.5
    ).astype(int)
    current_year_df = current_year_df.sort_values(
        ["predicted_opportunity_proba", "import_value_usd"], ascending=[False, False]
    ).reset_index(drop=True)
    current_year_df["rank_within_hs6"] = current_year_df.groupby("hs6").cumcount() + 1
    return current_year_df


def fit_full_model_and_score_current_year(
    base: pd.DataFrame,
    chosen_model_name: str,
    config: PredictiveConfig,
) -> pd.DataFrame:
    model_kind = "logistic_regression" if chosen_model_name.startswith("logistic_regression") else "random_forest"
    pipeline = fit_full_model(base, model_kind, PRIMARY_TARGET)
    current_year_df = score_current_year(pipeline, config)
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
    regression_df = evaluate_regression_benchmark(supervised, config)

    LOGGER.info("Training classification models (principal: %s)", PRIMARY_TARGET)
    primary_df, best_pipeline, best_predictions = train_classification_models(supervised, config, PRIMARY_TARGET)

    LOGGER.info("Training classification models (referencia: %s)", REFERENCE_TARGET)
    reference_df, _, _ = train_classification_models(supervised, config, REFERENCE_TARGET)

    comparison_df = pd.concat([primary_df, reference_df, regression_df], ignore_index=True, sort=False)
    comparison_df.to_csv(MODEL_COMPARISON_PATH, index=False, encoding="utf-8-sig")

    LOGGER.info("Rolling backtest over %s", config.backtest_years)
    backtest = pd.concat(
        [rolling_backtest(supervised, config, t) for t in (PRIMARY_TARGET, REFERENCE_TARGET)],
        ignore_index=True,
    )
    backtest.to_csv(BACKTEST_PATH, index=False, encoding="utf-8-sig")
    backtest_summary = summarize_backtest(backtest)
    backtest_summary.to_csv(BACKTEST_SUMMARY_PATH, index=False, encoding="utf-8-sig")
    LOGGER.info("Backtest summary:\n%s", backtest_summary.to_string(index=False))

    best_model_name = primary_df[primary_df["task_type"] == "classification"].iloc[0]["approach_name"]
    LOGGER.info("Selected model: %s", best_model_name)

    best_predictions = best_predictions.sort_values("y_proba", ascending=False).reset_index(drop=True)
    best_predictions.to_csv(TEST_PREDICTIONS_PATH, index=False, encoding="utf-8-sig")

    primary_data = labeled_rows(supervised, PRIMARY_TARGET)
    X_test = primary_data.loc[primary_data["year"] == config.test_year, FEATURE_COLS]
    # Las predicciones se ordenaron por probabilidad; para graficos se recalculan en el orden de X_test.
    y_true = primary_data.loc[X_test.index, PRIMARY_TARGET].astype(int)
    y_proba = pd.Series(best_pipeline.predict_proba(X_test)[:, 1], index=X_test.index)
    y_pred = (y_proba >= 0.5).astype(int)
    save_evaluation_plots(y_true, y_pred, y_proba, best_pipeline, X_test, TARGET_LABELS[PRIMARY_TARGET])

    LOGGER.info("Scoring current markets for prospective opportunity ranking")
    current_scored = fit_full_model_and_score_current_year(
        supervised,
        chosen_model_name=best_model_name,
        config=config,
    )

    report = classification_report(y_true, y_pred, digits=3)
    report_path = OUTPUTS_DIR / "predictive_classification_report.txt"
    report_path.write_text(f"Target: {PRIMARY_TARGET}\n\n{report}", encoding="utf-8")

    LOGGER.info("Saved model comparison -> %s", MODEL_COMPARISON_PATH)
    LOGGER.info("Saved test predictions -> %s", TEST_PREDICTIONS_PATH)
    LOGGER.info("Saved current market ranking -> %s", TOP_2024_PATH)
    LOGGER.info("Current scored rows for %s: %s", int(current_scored['year'].max()), len(current_scored))


if __name__ == "__main__":
    main()
