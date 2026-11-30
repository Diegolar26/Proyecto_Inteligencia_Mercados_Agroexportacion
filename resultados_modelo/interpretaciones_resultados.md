# Interpretaciones de resultados

## matriz_confusion_random_forest
- Archivo: `matriz_confusion_random_forest.png / matriz_confusion_random_forest.csv`
- Interpretacion: Target: Ecuador gana mas de 0,1 pp de cuota en t+1 (mercados >= 1 M USD). La accuracy fue 0.818, pero con solo 15% de positivos la accuracy no es la metrica relevante; conviene leer precision y recall de la clase positiva.

## metricas_clasificacion_random_forest
- Archivo: `metricas_clasificacion_random_forest.csv`
- Interpretacion: El Random Forest alcanza ROC AUC 0.869 y Average Precision 0.472. La regla simple (ordenar por cuota actual de Ecuador) logra 0.812 y 0.340: el aporte real del modelo es la diferencia (+0.057 AUC, +0.132 AP), frente a una tasa base de 15%.

## curva_roc_random_forest
- Archivo: `curva_roc_random_forest.png`
- Interpretacion: La curva ROC se compara con la regla simple (cuota actual): el modelo queda por encima en casi todo el rango, aunque la regla simple ya explica buena parte de la senal.

## curva_precision_recall_random_forest
- Archivo: `curva_precision_recall_random_forest.png`
- Interpretacion: En Precision-Recall la mejora sobre la regla simple es mas visible en la zona de alta precision, que es la relevante para elegir pocos mercados prioritarios.

## importancia_variables_random_forest
- Archivo: `importancia_variables_random_forest.png / importancia_variables_random_forest.csv`
- Interpretacion: La importancia de variables muestra que la cuota actual de Ecuador, su variacion reciente y el producto explican buena parte de la prediccion; el tamano del mercado pesa menos que en la formulacion original.

## top10_oportunidades_predictivas
- Archivo: `top10_oportunidades_predictivas.csv`
- Interpretacion: La principal oportunidad predictiva corresponde a Banano de exportacion fruta fresca hacia SVN, con probabilidad estimada de 0.866.

## clusters_kmeans_pca
- Archivo: `clusters_kmeans_pca.png`
- Interpretacion: El grafico PCA muestra la separacion de segmentos internacionales; el cluster 0 concentra el mayor numero de observaciones.

## resumen_clusters
- Archivo: `resumen_clusters.csv`
- Interpretacion: La tabla resume el perfil economico de cada cluster y facilita la interpretacion estrategica de mercados maduros, emergentes y atipicos.

## matriz_correlacion_variables
- Archivo: `matriz_correlacion_variables.png / matriz_correlacion_variables.csv`
- Interpretacion: La matriz de correlacion ayuda a identificar relaciones lineales entre predictores y a justificar la seleccion de variables usadas en el modelo.

