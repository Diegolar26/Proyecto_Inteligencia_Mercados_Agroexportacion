# Interpretacion complementaria de resultados

## Inferencias clave del modelo

- **accuracy** (0.918): El modelo clasifica correctamente el 91.8% de los casos del conjunto de prueba. Implicacion: El sistema es confiable para una primera priorizacion de mercados.
- **precision** (0.737): Cuando el modelo marca una oportunidad, acierta en aproximadamente el 73.7% de los casos. Implicacion: Reduce falsos positivos y mejora la eficiencia de la prospeccion comercial.
- **recall** (0.917): El modelo detecta aproximadamente el 91.7% de las oportunidades reales. Implicacion: Minimiza el riesgo de dejar fuera mercados potencialmente atractivos.
- **f1_score** (0.817): El equilibrio entre precision y recall es de 0.817, lo que indica desempeno consistente. Implicacion: Permite balancear entre capturar oportunidades y evitar ruido excesivo.
- **roc_auc** (0.973): El ROC AUC de 0.973 indica alta capacidad para separar mercados atractivos y no atractivos. Implicacion: El score predictivo puede usarse para ranking de oportunidades con buen poder discriminante.
- **average_precision** (0.899): El Average Precision de 0.899 confirma buen rendimiento para priorizar casos positivos. Implicacion: El ranking comercial generado por el modelo es util para focalizar esfuerzos exportadores.
- **balanced_accuracy** (0.917): La balanced accuracy de 0.917 muestra que el modelo no depende solo de la clase mayoritaria. Implicacion: Aporta estabilidad en escenarios donde las oportunidades reales son menos frecuentes.

## Lectura regional

La region con mayor numero de oportunidades en el ranking actual es **Europa**, con 30 mercados priorizados y una probabilidad promedio de 0.943.
