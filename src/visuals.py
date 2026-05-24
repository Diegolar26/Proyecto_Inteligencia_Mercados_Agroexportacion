import matplotlib.pyplot as plt
import seaborn as sns


def plot_clusters(df, hue_col="cluster_kmeans", size_col="import_value_usd"):
    plt.figure(figsize=(10, 6))
    sns.scatterplot(
        data=df,
        x="pc1",
        y="pc2",
        hue=hue_col,
        size=size_col,
        sizes=(20, 250),
        alpha=0.7,
        palette="tab10",
    )
    plt.title("Clusters de mercados internacionales (PCA)")
    plt.xlabel("PC1")
    plt.ylabel("PC2")
    plt.tight_layout()
    return plt.gca()


def plot_top_opportunities(df, n=20):
    view = df.head(n).copy()
    view["market_hs"] = view["partner_iso3"].astype(str) + "-" + view["hs6"].astype(str)

    plt.figure(figsize=(12, 6))
    sns.barplot(data=view, x="opportunity_score", y="market_hs", palette="viridis")
    plt.title(f"Top {n} oportunidades de exportacion")
    plt.xlabel("Opportunity score")
    plt.ylabel("Mercado-HS6")
    plt.tight_layout()
    return plt.gca()
