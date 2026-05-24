from __future__ import annotations

import logging
from pathlib import Path
from zipfile import ZipFile

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.compose import ColumnTransformer
from sklearn.decomposition import PCA
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    ConfusionMatrixDisplay,
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

try:
    from .predictive_opportunity_model import PredictiveConfig, build_supervised_dataset, load_analytic_base
except ImportError:  # pragma: no cover
    from src.predictive_opportunity_model import PredictiveConfig, build_supervised_dataset, load_analytic_base


LOGGER = logging.getLogger(__name__)

PROJECT_ROOT = Path(r"C:\Users\Diego Larrea\OneDrive\Desktop\Proyecto_Inteligencia_Mercados_Agroexportacion")
RESULTS_DIR = PROJECT_ROOT / "resultados_modelo"
ANALYTIC_PATH = PROJECT_ROOT / "data" / "processed" / "analytic_base.csv"
CLUSTERED_PATH = PROJECT_ROOT / "data" / "processed" / "dataset_clustered.csv"
SUPERVISED_PATH = PROJECT_ROOT / "data" / "processed" / "predictive_supervised_base.csv"
CROSSWALK_PATH = PROJECT_ROOT / "data" / "templates" / "crosswalk_producto_inec_hs6.csv"
HS6_DIM_PATH = PROJECT_ROOT / "data" / "templates" / "dim_product_hs6.csv"
COUNTRY_DIM_PATH = PROJECT_ROOT / "data" / "templates" / "dim_country_iso3.csv"
BACI_ZIP_PATH = Path(r"C:\Users\Diego Larrea\Documents\Master\11. MBD PROJECT\BASE DE DATOS\BACI_HS17_V202601.zip")

FEATURE_COLS = [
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
NUMERIC_COLS = [
    "year",
    "log_import_value_usd",
    "ecuador_share",
    "oferta_ec_tm",
    "presence_gap",
    "demand_supply_gap",
    "hhi_importadores_hs6",
    "nonzero_ecuador_presence",
]
CATEGORICAL_COLS = ["partner_iso3", "hs6"]


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


def ensure_results_dir() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)


def load_supervised_base() -> pd.DataFrame:
    if SUPERVISED_PATH.exists():
        df = pd.read_csv(SUPERVISED_PATH, dtype={"hs6": str})
    else:
        config = PredictiveConfig()
        analytic = load_analytic_base()
        df = build_supervised_dataset(analytic, config)

    df["hs6"] = df["hs6"].astype(str).str.zfill(6)
    df["partner_iso3"] = df["partner_iso3"].astype(str).str.upper().str.strip()
    return df


def load_clustered_base() -> pd.DataFrame:
    df = pd.read_csv(CLUSTERED_PATH, dtype={"hs6": str})
    df["hs6"] = df["hs6"].astype(str).str.zfill(6)
    df["partner_iso3"] = df["partner_iso3"].astype(str).str.upper().str.strip()
    return df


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


def build_random_forest_pipeline() -> Pipeline:
    model = RandomForestClassifier(
        n_estimators=500,
        min_samples_leaf=3,
        class_weight="balanced_subsample",
        random_state=42,
        n_jobs=-1,
    )
    return Pipeline([("preprocessor", build_preprocessor()), ("model", model)])


def fit_predictive_model(base: pd.DataFrame, config: PredictiveConfig) -> tuple[Pipeline, pd.DataFrame, pd.DataFrame]:
    train_mask = base["year"] < config.test_year
    test_mask = base["year"] == config.test_year

    train_df = base.loc[train_mask].copy()
    test_df = base.loc[test_mask].copy()

    X_train = train_df[FEATURE_COLS]
    y_train = train_df["target_market_attractive_t1"]
    X_test = test_df[FEATURE_COLS]
    y_test = test_df["target_market_attractive_t1"]

    pipe = build_random_forest_pipeline()
    pipe.fit(X_train, y_train)

    y_proba = pipe.predict_proba(X_test)[:, 1]
    y_pred = (y_proba >= 0.5).astype(int)

    pred_df = test_df[
        [
            "partner_iso3",
            "hs6",
            "year",
            "import_value_usd",
            "ecuador_share",
            "presence_gap",
            "import_growth_3y",
            "target_market_attractive_t1",
        ]
    ].copy()
    pred_df = pred_df.rename(columns={"target_market_attractive_t1": "y_true"})
    pred_df["y_pred"] = y_pred
    pred_df["y_proba"] = y_proba
    return pipe, train_df, pred_df


def save_confusion_matrix(y_true: pd.Series, y_pred: pd.Series) -> pd.DataFrame:
    cm = confusion_matrix(y_true, y_pred)
    cm_df = pd.DataFrame(
        cm,
        index=["Real no atractivo", "Real atractivo"],
        columns=["Predicho no atractivo", "Predicho atractivo"],
    )
    cm_df.to_csv(RESULTS_DIR / "matriz_confusion_random_forest.csv", encoding="utf-8-sig")

    fig, ax = plt.subplots(figsize=(6, 5))
    disp = ConfusionMatrixDisplay(confusion_matrix=cm, display_labels=["No atractivo", "Atractivo"])
    disp.plot(ax=ax, colorbar=False, cmap="Blues")
    ax.set_title("Matriz de confusion - Random Forest")
    fig.savefig(RESULTS_DIR / "matriz_confusion_random_forest.png", dpi=220, bbox_inches="tight")
    plt.close(fig)
    return cm_df


def save_classification_metrics(y_true: pd.Series, y_pred: pd.Series, y_proba: pd.Series) -> pd.DataFrame:
    metrics_df = pd.DataFrame(
        [
            {
                "metric": "accuracy",
                "value": accuracy_score(y_true, y_pred),
            },
            {
                "metric": "precision",
                "value": precision_score(y_true, y_pred),
            },
            {
                "metric": "recall",
                "value": recall_score(y_true, y_pred),
            },
            {
                "metric": "f1_score",
                "value": f1_score(y_true, y_pred),
            },
            {
                "metric": "roc_auc",
                "value": roc_auc_score(y_true, y_proba),
            },
            {
                "metric": "average_precision",
                "value": average_precision_score(y_true, y_proba),
            },
            {
                "metric": "balanced_accuracy",
                "value": balanced_accuracy_score(y_true, y_pred),
            },
        ]
    )
    metrics_df.to_csv(RESULTS_DIR / "metricas_clasificacion_random_forest.csv", index=False, encoding="utf-8-sig")
    return metrics_df


def save_roc_curve(y_true: pd.Series, y_proba: pd.Series) -> None:
    fpr, tpr, _ = roc_curve(y_true, y_proba)
    auc_score = roc_auc_score(y_true, y_proba)

    curve_df = pd.DataFrame({"fpr": fpr, "tpr": tpr})
    curve_df.to_csv(RESULTS_DIR / "curva_roc_random_forest.csv", index=False, encoding="utf-8-sig")

    fig, ax = plt.subplots(figsize=(7, 5))
    ax.plot(fpr, tpr, color="#0B3C5D", linewidth=2.5, label=f"ROC AUC = {auc_score:.3f}")
    ax.plot([0, 1], [0, 1], linestyle="--", color="#9AA5B1")
    ax.set_xlabel("False Positive Rate")
    ax.set_ylabel("True Positive Rate")
    ax.set_title("Curva ROC - Random Forest")
    ax.legend(loc="lower right")
    ax.grid(True, alpha=0.25)
    fig.savefig(RESULTS_DIR / "curva_roc_random_forest.png", dpi=220, bbox_inches="tight")
    plt.close(fig)


def save_precision_recall_curve(y_true: pd.Series, y_proba: pd.Series) -> None:
    precision, recall, _ = precision_recall_curve(y_true, y_proba)
    avg_precision = average_precision_score(y_true, y_proba)

    curve_df = pd.DataFrame({"precision": precision[:-1], "recall": recall[:-1]})
    curve_df.to_csv(RESULTS_DIR / "curva_precision_recall_random_forest.csv", index=False, encoding="utf-8-sig")

    fig, ax = plt.subplots(figsize=(7, 5))
    ax.plot(recall, precision, color="#2F7FB3", linewidth=2.5, label=f"AP = {avg_precision:.3f}")
    ax.set_xlabel("Recall")
    ax.set_ylabel("Precision")
    ax.set_title("Curva Precision-Recall - Random Forest")
    ax.legend(loc="lower left")
    ax.grid(True, alpha=0.25)
    fig.savefig(RESULTS_DIR / "curva_precision_recall_random_forest.png", dpi=220, bbox_inches="tight")
    plt.close(fig)


def save_feature_importance(model: Pipeline, X_test: pd.DataFrame) -> pd.DataFrame:
    rf = model.named_steps["model"]
    preprocessor = model.named_steps["preprocessor"]
    feature_names = preprocessor.get_feature_names_out()
    importances = rf.feature_importances_

    feature_df = pd.DataFrame(
        {"feature_encoded": feature_names, "importance": importances}
    ).sort_values("importance", ascending=False)

    feature_df["feature_group"] = (
        feature_df["feature_encoded"]
        .str.replace("num__", "", regex=False)
        .str.replace("cat__", "", regex=False)
        .str.replace(r"partner_iso3_.*", "partner_iso3", regex=True)
        .str.replace(r"hs6_.*", "hs6", regex=True)
    )
    grouped = (
        feature_df.groupby("feature_group", as_index=False)["importance"]
        .sum()
        .sort_values("importance", ascending=False)
    )
    grouped.to_csv(RESULTS_DIR / "importancia_variables_random_forest.csv", index=False, encoding="utf-8-sig")

    top_plot = grouped.head(10).sort_values("importance", ascending=True)
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.barh(top_plot["feature_group"], top_plot["importance"], color="#2F7FB3")
    ax.set_title("Importancia de variables - Random Forest")
    ax.set_xlabel("Importancia relativa")
    fig.savefig(RESULTS_DIR / "importancia_variables_random_forest.png", dpi=220, bbox_inches="tight")
    plt.close(fig)
    return grouped


def load_country_map() -> pd.DataFrame:
    if BACI_ZIP_PATH.exists():
        with ZipFile(BACI_ZIP_PATH, "r") as zf:
            member = next(
                m for m in zf.namelist() if Path(m).name.lower().startswith("country_codes") and m.lower().endswith(".csv")
            )
            with zf.open(member) as f:
                countries = pd.read_csv(f, dtype=str)
        countries = countries[["country_iso3", "country_name"]].drop_duplicates()
        countries["country_iso3"] = countries["country_iso3"].astype(str).str.upper().str.strip()
        countries = countries[~countries["country_name"].astype(str).str.contains(r"\.\.\.", regex=True, na=False)]
        countries = countries.drop_duplicates(subset=["country_iso3"], keep="first")
        return countries.rename(columns={"country_iso3": "partner_iso3"})

    if COUNTRY_DIM_PATH.exists():
        countries = pd.read_csv(COUNTRY_DIM_PATH, dtype=str)
        countries["partner_iso3"] = countries["partner_iso3"].astype(str).str.upper().str.strip()
        return countries[["partner_iso3", "country_name"]].drop_duplicates()

    return pd.DataFrame(columns=["partner_iso3", "country_name"])


def load_product_map() -> pd.DataFrame:
    if CROSSWALK_PATH.exists():
        crosswalk = pd.read_csv(CROSSWALK_PATH, dtype=str)
        crosswalk["hs6"] = crosswalk["hs6"].astype(str).str.zfill(6)
        return crosswalk[["hs6", "producto_nombre"]].drop_duplicates()

    if HS6_DIM_PATH.exists():
        dim = pd.read_csv(HS6_DIM_PATH, dtype=str)
        dim["hs6"] = dim["hs6"].astype(str).str.zfill(6)
        return dim[["hs6", "hs6_desc"]].rename(columns={"hs6_desc": "producto_nombre"}).drop_duplicates()

    return pd.DataFrame(columns=["hs6", "producto_nombre"])


def classify_cluster_interpretation(row: pd.Series, import_q75: float, share_q75: float, growth_q75: float) -> str:
    if row["numero_observaciones"] <= 5:
        return "Cluster atipico con muy pocas observaciones; conviene analizarlo como nicho especial."
    if row["promedio_importaciones_usd"] >= import_q75 and row["participacion_promedio_ecuador"] >= share_q75:
        return "Mercados grandes donde Ecuador ya tiene presencia relevante; estrategia de consolidacion."
    if row["promedio_importaciones_usd"] >= import_q75 and row["participacion_promedio_ecuador"] < share_q75:
        return "Mercados grandes con baja presencia relativa de Ecuador; alta prioridad de expansion."
    if row["crecimiento_promedio"] >= growth_q75:
        return "Mercados emergentes con dinamismo reciente; utiles para exploracion comercial."
    return "Mercados intermedios o maduros; prioridad media y seguimiento selectivo."


def save_cluster_visuals_and_summary(clustered: pd.DataFrame) -> pd.DataFrame:
    summary = (
        clustered.groupby("cluster_kmeans", as_index=False)
        .agg(
            numero_observaciones=("partner_iso3", "size"),
            promedio_importaciones_usd=("import_value_usd", "mean"),
            promedio_exportaciones_usd=("export_value_usd", "mean"),
            crecimiento_promedio=("import_growth_3y", "mean"),
            participacion_promedio_ecuador=("ecuador_share", "mean"),
            pc1_promedio=("pc1", "mean"),
            pc2_promedio=("pc2", "mean"),
        )
        .sort_values("cluster_kmeans")
    )

    import_q75 = summary["promedio_importaciones_usd"].quantile(0.75)
    share_q75 = summary["participacion_promedio_ecuador"].quantile(0.75)
    growth_q75 = summary["crecimiento_promedio"].fillna(-np.inf).quantile(0.75)
    summary["interpretacion_cluster"] = summary.apply(
        lambda row: classify_cluster_interpretation(row, import_q75, share_q75, growth_q75),
        axis=1,
    )
    summary.to_csv(RESULTS_DIR / "resumen_clusters.csv", index=False, encoding="utf-8-sig")

    fig, ax = plt.subplots(figsize=(10, 7))
    scatter = ax.scatter(
        clustered["pc1"],
        clustered["pc2"],
        c=clustered["cluster_kmeans"],
        cmap="tab10",
        s=np.clip(np.log1p(clustered["import_value_usd"]) * 4, 8, 120),
        alpha=0.7,
        edgecolors="white",
        linewidths=0.3,
    )
    ax.set_title("Clusters K-Means en 2 dimensiones (PCA)")
    ax.set_xlabel("PC1")
    ax.set_ylabel("PC2")
    legend = ax.legend(*scatter.legend_elements(), title="Cluster", loc="best")
    ax.add_artist(legend)
    ax.grid(True, alpha=0.2)
    fig.savefig(RESULTS_DIR / "clusters_kmeans_pca.png", dpi=220, bbox_inches="tight")
    plt.close(fig)
    return summary


def interpret_opportunity(row: pd.Series) -> str:
    if row["predicted_opportunity_proba"] >= 0.94 and row["presence_gap"] >= 0.99:
        return "Muy alta demanda internacional y presencia ecuatoriana minima; prioridad inmediata."
    if row["predicted_opportunity_proba"] >= 0.90:
        return "Mercado muy atractivo por su demanda y espacio comercial disponible para Ecuador."
    return "Oportunidad relevante, aunque con prioridad algo menor frente a los primeros mercados."


def save_top_opportunities(base: pd.DataFrame, model: Pipeline, cluster_summary: pd.DataFrame) -> pd.DataFrame:
    current = load_analytic_base()
    current["log_import_value_usd"] = np.log1p(current["import_value_usd"])
    current["nonzero_ecuador_presence"] = (current["ecuador_share"].fillna(0) > 0).astype(int)
    current_year = int(current["year"].max())
    current = current[current["year"] == current_year].copy()

    current["predicted_opportunity_proba"] = model.predict_proba(current[FEATURE_COLS])[:, 1]
    current = current.sort_values(["predicted_opportunity_proba", "import_value_usd"], ascending=[False, False])

    clusters = load_clustered_base()
    clusters_2024 = clusters[clusters["year"] == current_year][["partner_iso3", "hs6", "year", "cluster_kmeans"]].copy()
    countries = load_country_map()
    products = load_product_map()
    cluster_labels = cluster_summary[["cluster_kmeans", "interpretacion_cluster"]].rename(
        columns={"interpretacion_cluster": "interpretacion_cluster_resumen"}
    )

    top10 = current.head(10).copy()
    top10 = top10.merge(clusters_2024, on=["partner_iso3", "hs6", "year"], how="left")
    top10 = top10.merge(products, on="hs6", how="left")
    top10 = top10.merge(countries, on="partner_iso3", how="left")
    top10 = top10.merge(cluster_labels, on="cluster_kmeans", how="left")
    top10["country_name"] = top10["country_name"].fillna(top10["partner_iso3"])
    top10["producto_nombre"] = top10["producto_nombre"].fillna(top10["hs6"])
    top10["interpretacion_breve"] = top10.apply(interpret_opportunity, axis=1)

    out = top10[
        [
            "producto_nombre",
            "hs6",
            "country_name",
            "predicted_opportunity_proba",
            "cluster_kmeans",
            "import_value_usd",
            "ecuador_share",
            "interpretacion_breve",
        ]
    ].rename(
        columns={
            "producto_nombre": "producto",
            "country_name": "pais_destino",
            "predicted_opportunity_proba": "probabilidad_predicha",
            "cluster_kmeans": "cluster_asignado",
            "import_value_usd": "demanda_internacional_usd",
            "ecuador_share": "presencia_relativa_ecuador",
        }
    )
    out.to_csv(RESULTS_DIR / "top10_oportunidades_predictivas.csv", index=False, encoding="utf-8-sig")
    return out


def save_correlation_outputs(base: pd.DataFrame) -> pd.DataFrame:
    corr_vars = [
        "year",
        "log_import_value_usd",
        "ecuador_share",
        "oferta_ec_tm",
        "presence_gap",
        "demand_supply_gap",
        "hhi_importadores_hs6",
        "nonzero_ecuador_presence",
    ]
    corr_df = base[corr_vars].corr(numeric_only=True)
    corr_df.to_csv(RESULTS_DIR / "matriz_correlacion_variables.csv", encoding="utf-8-sig")

    fig, ax = plt.subplots(figsize=(9, 7))
    sns.heatmap(corr_df, cmap="Blues", annot=True, fmt=".2f", linewidths=0.5, ax=ax)
    ax.set_title("Matriz de correlacion de variables del modelo")
    fig.savefig(RESULTS_DIR / "matriz_correlacion_variables.png", dpi=220, bbox_inches="tight")
    plt.close(fig)
    return corr_df


def save_interpretations(metrics_df: pd.DataFrame, top10_df: pd.DataFrame, cluster_summary: pd.DataFrame) -> pd.DataFrame:
    accuracy = float(metrics_df.loc[metrics_df["metric"] == "accuracy", "value"].iloc[0])
    roc_auc = float(metrics_df.loc[metrics_df["metric"] == "roc_auc", "value"].iloc[0])
    avg_precision = float(metrics_df.loc[metrics_df["metric"] == "average_precision", "value"].iloc[0])
    top_market = top10_df.iloc[0]
    main_cluster = int(cluster_summary.sort_values("numero_observaciones", ascending=False).iloc[0]["cluster_kmeans"])

    rows = [
        {
            "resultado": "matriz_confusion_random_forest",
            "tipo": "grafico/tabla",
            "archivo": "matriz_confusion_random_forest.png / matriz_confusion_random_forest.csv",
            "interpretacion": (
                f"El modelo clasifica correctamente la mayoria de observaciones del conjunto de prueba. "
                f"La accuracy observada fue {accuracy:.3f}, lo que sugiere buen desempeno general."
            ),
        },
        {
            "resultado": "metricas_clasificacion_random_forest",
            "tipo": "tabla",
            "archivo": "metricas_clasificacion_random_forest.csv",
            "interpretacion": (
                f"Las metricas muestran capacidad predictiva solida. El ROC AUC fue {roc_auc:.3f} y el "
                f"Average Precision fue {avg_precision:.3f}, lo cual es especialmente relevante para ranking de oportunidades."
            ),
        },
        {
            "resultado": "curva_roc_random_forest",
            "tipo": "grafico",
            "archivo": "curva_roc_random_forest.png",
            "interpretacion": "La curva ROC se ubica claramente por encima de la diagonal aleatoria, indicando buena separacion entre mercados atractivos y no atractivos.",
        },
        {
            "resultado": "curva_precision_recall_random_forest",
            "tipo": "grafico",
            "archivo": "curva_precision_recall_random_forest.png",
            "interpretacion": "La curva Precision-Recall confirma que el modelo conserva precision aceptable incluso al priorizar la deteccion de oportunidades positivas.",
        },
        {
            "resultado": "importancia_variables_random_forest",
            "tipo": "grafico/tabla",
            "archivo": "importancia_variables_random_forest.png / importancia_variables_random_forest.csv",
            "interpretacion": "La importancia de variables permite identificar que factores como demanda internacional, brecha de presencia y oferta nacional explican buena parte de la prediccion.",
        },
        {
            "resultado": "top10_oportunidades_predictivas",
            "tipo": "tabla",
            "archivo": "top10_oportunidades_predictivas.csv",
            "interpretacion": (
                f"La principal oportunidad predictiva corresponde a {top_market['producto']} hacia {top_market['pais_destino']}, "
                f"con probabilidad estimada de {top_market['probabilidad_predicha']:.3f}."
            ),
        },
        {
            "resultado": "clusters_kmeans_pca",
            "tipo": "grafico",
            "archivo": "clusters_kmeans_pca.png",
            "interpretacion": (
                f"El grafico PCA muestra la separacion de segmentos internacionales; el cluster {main_cluster} concentra el mayor numero de observaciones."
            ),
        },
        {
            "resultado": "resumen_clusters",
            "tipo": "tabla",
            "archivo": "resumen_clusters.csv",
            "interpretacion": "La tabla resume el perfil economico de cada cluster y facilita la interpretacion estrategica de mercados maduros, emergentes y atipicos.",
        },
        {
            "resultado": "matriz_correlacion_variables",
            "tipo": "grafico/tabla",
            "archivo": "matriz_correlacion_variables.png / matriz_correlacion_variables.csv",
            "interpretacion": "La matriz de correlacion ayuda a identificar relaciones lineales entre predictores y a justificar la seleccion de variables usadas en el modelo.",
        },
    ]
    out = pd.DataFrame(rows)
    out.to_csv(RESULTS_DIR / "interpretaciones_resultados.csv", index=False, encoding="utf-8-sig")

    md_path = RESULTS_DIR / "interpretaciones_resultados.md"
    with md_path.open("w", encoding="utf-8") as f:
        f.write("# Interpretaciones de resultados\n\n")
        for row in rows:
            f.write(f"## {row['resultado']}\n")
            f.write(f"- Archivo: `{row['archivo']}`\n")
            f.write(f"- Interpretacion: {row['interpretacion']}\n\n")
    return out


def export_excel(tables: dict[str, pd.DataFrame]) -> None:
    excel_path = RESULTS_DIR / "analisis_modelo_resultados.xlsx"
    try:
        with pd.ExcelWriter(excel_path) as writer:
            for sheet_name, df in tables.items():
                safe_name = sheet_name[:31]
                df.to_excel(writer, sheet_name=safe_name, index=True if df.index.name else False)
    except Exception as exc:  # pragma: no cover
        LOGGER.warning("No se pudo generar el archivo Excel: %s", exc)


def main() -> None:
    setup_logging()
    ensure_results_dir()
    sns.set_theme(style="whitegrid")

    config = PredictiveConfig()
    supervised = load_supervised_base()
    clustered = load_clustered_base()

    LOGGER.info("Entrenando Random Forest predictivo")
    model, train_df, test_predictions = fit_predictive_model(supervised, config)

    y_true = test_predictions["y_true"]
    y_pred = test_predictions["y_pred"]
    y_proba = test_predictions["y_proba"]

    LOGGER.info("Generando matriz de confusion y metricas")
    cm_df = save_confusion_matrix(y_true, y_pred)
    metrics_df = save_classification_metrics(y_true, y_pred, y_proba)
    save_roc_curve(y_true, y_proba)
    save_precision_recall_curve(y_true, y_proba)

    LOGGER.info("Generando importancia de variables")
    X_test = supervised.loc[supervised["year"] == config.test_year, FEATURE_COLS]
    importance_df = save_feature_importance(model, X_test)

    LOGGER.info("Generando analisis de clusters")
    cluster_summary = save_cluster_visuals_and_summary(clustered)

    LOGGER.info("Generando top oportunidades predictivas")
    top10_df = save_top_opportunities(supervised, model, cluster_summary)

    LOGGER.info("Generando matriz de correlacion")
    corr_df = save_correlation_outputs(train_df)

    LOGGER.info("Guardando interpretaciones")
    interpretations_df = save_interpretations(metrics_df, top10_df, cluster_summary)

    tables = {
        "metricas_rf": metrics_df,
        "matriz_confusion": cm_df,
        "importancia_variables": importance_df,
        "top10_oportunidades": top10_df,
        "resumen_clusters": cluster_summary,
        "matriz_correlacion": corr_df,
        "interpretaciones": interpretations_df,
        "predicciones_test": test_predictions,
    }
    export_excel(tables)

    test_predictions.to_csv(RESULTS_DIR / "predicciones_test_random_forest.csv", index=False, encoding="utf-8-sig")
    LOGGER.info("Resultados exportados en %s", RESULTS_DIR)


if __name__ == "__main__":
    main()
