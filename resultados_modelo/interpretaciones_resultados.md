# Interpretaciones de resultados

## matriz_confusion_random_forest
- Archivo: `matriz_confusion_random_forest.png / matriz_confusion_random_forest.csv`
- Interpretacion: El modelo clasifica correctamente la mayoria de observaciones del conjunto de prueba. La accuracy observada fue 0.918, lo que sugiere buen desempeno general.

## metricas_clasificacion_random_forest
- Archivo: `metricas_clasificacion_random_forest.csv`
- Interpretacion: Las metricas muestran capacidad predictiva solida. El ROC AUC fue 0.973 y el Average Precision fue 0.899, lo cual es especialmente relevante para ranking de oportunidades.

## curva_roc_random_forest
- Archivo: `curva_roc_random_forest.png`
- Interpretacion: La curva ROC se ubica claramente por encima de la diagonal aleatoria, indicando buena separacion entre mercados atractivos y no atractivos.

## curva_precision_recall_random_forest
- Archivo: `curva_precision_recall_random_forest.png`
- Interpretacion: La curva Precision-Recall confirma que el modelo conserva precision aceptable incluso al priorizar la deteccion de oportunidades positivas.

## importancia_variables_random_forest
- Archivo: `importancia_variables_random_forest.png / importancia_variables_random_forest.csv`
- Interpretacion: La importancia de variables permite identificar que factores como demanda internacional, brecha de presencia y oferta nacional explican buena parte de la prediccion.

## top10_oportunidades_predictivas
- Archivo: `top10_oportunidades_predictivas.csv`
- Interpretacion: La principal oportunidad predictiva corresponde a Aguacate fruta fresca hacia Spain, con probabilidad estimada de 0.925.

## clusters_kmeans_pca
- Archivo: `clusters_kmeans_pca.png`
- Interpretacion: El grafico PCA muestra la separacion de segmentos internacionales; el cluster 1 concentra el mayor numero de observaciones.

## resumen_clusters
- Archivo: `resumen_clusters.csv`
- Interpretacion: La tabla resume el perfil economico de cada cluster y facilita la interpretacion estrategica de mercados maduros, emergentes y atipicos.

## matriz_correlacion_variables
- Archivo: `matriz_correlacion_variables.png / matriz_correlacion_variables.csv`
- Interpretacion: La matriz de correlacion ayuda a identificar relaciones lineales entre predictores y a justificar la seleccion de variables usadas en el modelo.

