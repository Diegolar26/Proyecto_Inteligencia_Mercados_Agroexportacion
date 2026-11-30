from __future__ import annotations

import logging
import os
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
    from .predictive_opportunity_model import (
        CATEGORICAL_COLS,
        FEATURE_COLS,
        NUMERIC_COLS,
        PRIMARY_TARGET,
        PredictiveConfig,
        add_model_features,
        build_preprocessor,
        build_supervised_dataset,
        fit_full_model,
        labeled_rows,
        load_analytic_base,
        naive_baseline_score,
    )
except ImportError:  # pragma: no cover
    from src.predictive_opportunity_model import (
        CATEGORICAL_COLS,
        FEATURE_COLS,
        NUMERIC_COLS,
        PRIMARY_TARGET,
        PredictiveConfig,
        add_model_features,
        build_preprocessor,
        build_supervised_dataset,
        fit_full_model,
        labeled_rows,
        load_analytic_base,
        naive_baseline_score,
    )


LOGGER = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = PROJECT_ROOT / "resultados_modelo"
ANALYTIC_PATH = PROJECT_ROOT / "data" / "processed" / "analytic_base.csv"
CLUSTERED_PATH = PROJECT_ROOT / "data" / "processed" / "dataset_clustered.csv"
SUPERVISED_PATH = PROJECT_ROOT / "data" / "processed" / "predictive_supervised_base.csv"
CROSSWALK_PATH = PROJECT_ROOT / "data" / "templates" / "crosswalk_producto_inec_hs6.csv"
HS6_DIM_PATH = PROJECT_ROOT / "data" / "templates" / "dim_product_hs6.csv"
COUNTRY_DIM_PATH = PROJECT_ROOT / "data" / "templates" / "dim_country_iso3.csv"
BACI_ZIP_PATH = Path(
    os.environ.get("AGRO_BACI_ZIP_PATH", PROJECT_ROOT / "data" / "external" / "BACI_HS17_V202601.zip")
)

# FEATURE_COLS, NUMERIC_COLS y CATEGORICAL_COLS se importan del modelo predictivo
# para que ambos scripts usen exactamente las mismas variables.


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


def ensure_results_dir() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)


def load_supervised_base() -> pd.DataFrame:
    # Siempre se reconstruye desde analytic_base para no usar un cache desactualizado.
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
    data = labeled_rows(base, PRIMARY_TARGET)
    data["naive_score"] = naive_baseline_score(data, PRIMARY_TARGET, config)
    train_mask = data["year"] < config.test_year
    test_mask = data["year"] == config.test_year

    train_df = data.loc[train_mask].copy()
    test_df = data.loc[test_mask].copy()

    X_train = train_df[FEATURE_COLS]
    y_train = train_df[PRIMARY_TARGET].astype(int)
    X_test = test_df[FEATURE_COLS]
    y_test = test_df[PRIMARY_TARGET].astype(int)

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
            "naive_score",
            PRIMARY_TARGET,
        ]
    ].copy()
    pred_df = pred_df.rename(columns={PRIMARY_TARGET: "y_true"})
    pred_df["y_true"] = pred_df["y_true"].astype(int)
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


def save_classification_metrics(
    y_true: pd.Series, y_pred: pd.Series, y_proba: pd.Series, naive_score: pd.Series
) -> pd.DataFrame:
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
            {
                "metric": "positive_rate_test",
                "value": float(np.mean(y_true)),
            },
            {
                "metric": "roc_auc_naive_baseline",
                "value": roc_auc_score(y_true, naive_score),
            },
            {
                "metric": "average_precision_naive_baseline",
                "value": average_precision_score(y_true, naive_score),
            },
        ]
    )
    metrics_df.to_csv(RESULTS_DIR / "metricas_clasificacion_random_forest.csv", index=False, encoding="utf-8-sig")
    return metrics_df


def save_roc_curve(y_true: pd.Series, y_proba: pd.Series, naive_score: pd.Series) -> None:
    fpr, tpr, _ = roc_curve(y_true, y_proba)
    auc_score = roc_auc_score(y_true, y_proba)

    curve_df = pd.DataFrame({"fpr": fpr, "tpr": tpr})
    curve_df.to_csv(RESULTS_DIR / "curva_roc_random_forest.csv", index=False, encoding="utf-8-sig")

    fig, ax = plt.subplots(figsize=(7, 5))
    ax.plot(fpr, tpr, color="#0B3C5D", linewidth=2.5, label=f"Random Forest (AUC = {auc_score:.3f})")
    nfpr, ntpr, _ = roc_curve(y_true, naive_score)
    ax.plot(
        nfpr, ntpr, color="#E07A1F", linewidth=1.8,
        label=f"Regla simple: cuota actual (AUC = {roc_auc_score(y_true, naive_score):.3f})",
    )
    ax.plot([0, 1], [0, 1], linestyle="--", color="#9AA5B1")
    ax.set_xlabel("False Positive Rate")
    ax.set_ylabel("True Positive Rate")
    ax.set_title("Curva ROC - Random Forest")
    ax.legend(loc="lower right")
    ax.grid(True, alpha=0.25)
    fig.savefig(RESULTS_DIR / "curva_roc_random_forest.png", dpi=220, bbox_inches="tight")
    plt.close(fig)


def save_precision_recall_curve(y_true: pd.Series, y_proba: pd.Series, naive_score: pd.Series) -> None:
    precision, recall, _ = precision_recall_curve(y_true, y_proba)
    avg_precision = average_precision_score(y_true, y_proba)

    curve_df = pd.DataFrame({"precision": precision[:-1], "recall": recall[:-1]})
    curve_df.to_csv(RESULTS_DIR / "curva_precision_recall_random_forest.csv", index=False, encoding="utf-8-sig")

    fig, ax = plt.subplots(figsize=(7, 5))
    ax.plot(recall, precision, color="#2F7FB3", linewidth=2.5, label=f"Random Forest (AP = {avg_precision:.3f})")
    nprec, nrec, _ = precision_recall_curve(y_true, naive_score)
    ax.plot(
        nrec, nprec, color="#E07A1F", linewidth=1.8,
        label=f"Regla simple (AP = {average_precision_score(y_true, naive_score):.3f})",
    )
    ax.axhline(float(np.mean(y_true)), linestyle="--", color="#9AA5B1", label="Tasa base")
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
    share = float(row.get("ecuador_share", 0) or 0)
    if share < 0.01:
        return "Ecuador casi no esta presente y el modelo anticipa que puede ganar cuota: posible nicho de entrada."
    if share < 0.10:
        return "Presencia ecuatoriana baja con senales de ganar cuota: mercado para expandir."
    return "Ecuador ya tiene presencia relevante y el modelo anticipa que puede seguir ganando cuota: consolidar."


def save_top_opportunities(base: pd.DataFrame, model: Pipeline, cluster_summary: pd.DataFrame) -> pd.DataFrame:
    config = PredictiveConfig()
    current = add_model_features(load_analytic_base())
    current_year = int(current["year"].max())
    current = current[
        (current["year"] == current_year) & (current["import_value_usd"] >= config.min_market_size_usd)
    ].copy()

    # Para puntuar el anio actual se reentrena con todos los anios etiquetados
    # (igual que predictive_opportunity_model), no solo con el set de entrenamiento.
    full_model = fit_full_model(base, "random_forest", PRIMARY_TARGET)
    current["predicted_opportunity_proba"] = full_model.predict_proba(current[FEATURE_COLS])[:, 1]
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
    corr_vars = list(NUMERIC_COLS)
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
    roc_auc_naive = float(metrics_df.loc[metrics_df["metric"] == "roc_auc_naive_baseline", "value"].iloc[0])
    ap_naive = float(metrics_df.loc[metrics_df["metric"] == "average_precision_naive_baseline", "value"].iloc[0])
    base_rate = float(metrics_df.loc[metrics_df["metric"] == "positive_rate_test", "value"].iloc[0])
    top_market = top10_df.iloc[0]
    main_cluster = int(cluster_summary.sort_values("numero_observaciones", ascending=False).iloc[0]["cluster_kmeans"])

    rows = [
        {
            "resultado": "matriz_confusion_random_forest",
            "tipo": "grafico/tabla",
            "archivo": "matriz_confusion_random_forest.png / matriz_confusion_random_forest.csv",
            "interpretacion": (
                f"Target: Ecuador gana mas de 0,1 pp de cuota en t+1 (mercados >= 1 M USD). "
                f"La accuracy fue {accuracy:.3f}, pero con solo {base_rate:.0%} de positivos la accuracy "
                f"no es la metrica relevante; conviene leer precision y recall de la clase positiva."
            ),
        },
        {
            "resultado": "metricas_clasificacion_random_forest",
            "tipo": "tabla",
            "archivo": "metricas_clasificacion_random_forest.csv",
            "interpretacion": (
                f"El Random Forest alcanza ROC AUC {roc_auc:.3f} y Average Precision {avg_precision:.3f}. "
                f"La regla simple (ordenar por cuota actual de Ecuador) logra {roc_auc_naive:.3f} y {ap_naive:.3f}: "
                f"el aporte real del modelo es la diferencia ({roc_auc - roc_auc_naive:+.3f} AUC, "
                f"{avg_precision - ap_naive:+.3f} AP), frente a una tasa base de {base_rate:.0%}."
            ),
        },
        {
            "resultado": "curva_roc_random_forest",
            "tipo": "grafico",
            "archivo": "curva_roc_random_forest.png",
            "interpretacion": "La curva ROC se compara con la regla simple (cuota actual): el modelo queda por encima en casi todo el rango, aunque la regla simple ya explica buena parte de la senal.",
        },
        {
            "resultado": "curva_precision_recall_random_forest",
            "tipo": "grafico",
            "archivo": "curva_precision_recall_random_forest.png",
            "interpretacion": "En Precision-Recall la mejora sobre la regla simple es mas visible en la zona de alta precision, que es la relevante para elegir pocos mercados prioritarios.",
        },
        {
            "resultado": "importancia_variables_random_forest",
            "tipo": "grafico/tabla",
            "archivo": "importancia_variables_random_forest.png / importancia_variables_random_forest.csv",
            "interpretacion": "La importancia de variables muestra que la cuota actual de Ecuador, su variacion reciente y el producto explican buena parte de la prediccion; el tamano del mercado pesa menos que en la formulacion original.",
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
    naive_score = test_predictions["naive_score"]
    cm_df = save_confusion_matrix(y_true, y_pred)
    metrics_df = save_classification_metrics(y_true, y_pred, y_proba, naive_score)
    save_roc_curve(y_true, y_proba, naive_score)
    save_precision_recall_curve(y_true, y_proba, naive_score)

    LOGGER.info("Generando importancia de variables")
    primary = labeled_rows(supervised, PRIMARY_TARGET)
    X_test = primary.loc[primary["year"] == config.test_year, FEATURE_COLS]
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
