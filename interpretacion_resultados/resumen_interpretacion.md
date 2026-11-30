# Interpretacion complementaria de resultados

## Inferencias clave del modelo

- **accuracy** (0.818): El modelo clasifica correctamente el 81.8% de los casos del conjunto de prueba. Implicacion: Con pocas oportunidades reales la accuracy sobrestima el desempeno; leer junto a precision y recall.
- **precision** (0.446): Cuando el modelo marca una oportunidad, acierta en aproximadamente el 44.6% de los casos. Implicacion: Reduce falsos positivos y mejora la eficiencia de la prospeccion comercial.
- **recall** (0.820): El modelo detecta aproximadamente el 82.0% de las oportunidades reales. Implicacion: Minimiza el riesgo de dejar fuera mercados potencialmente atractivos.
- **f1_score** (0.578): El equilibrio entre precision y recall es de 0.578, lo que indica desempeno consistente. Implicacion: Permite balancear entre capturar oportunidades y evitar ruido excesivo.
- **roc_auc** (0.869): El ROC AUC de 0.869 indica la capacidad de separar mercados donde Ecuador gana cuota de los demas. Implicacion: Debe compararse con roc_auc_naive_baseline: el aporte del modelo es la diferencia entre ambos.
- **average_precision** (0.472): El Average Precision de 0.472 mide la calidad del ranking para los casos positivos. Implicacion: Compararlo con la tasa base y con la regla simple indica cuanto ayuda el modelo a focalizar la prospeccion.
- **balanced_accuracy** (0.818): La balanced accuracy de 0.818 muestra que el modelo no depende solo de la clase mayoritaria. Implicacion: Aporta estabilidad en escenarios donde las oportunidades reales son menos frecuentes.
- **positive_rate_test** (0.152): Solo el 15.2% de los mercados del anio de prueba registran ganancia de cuota de Ecuador. Implicacion: Es el acierto esperado si se eligieran mercados al azar; cualquier modelo util debe superarlo.
- **roc_auc_naive_baseline** (0.812): Una regla simple (ordenar por cuota actual de Ecuador) ya alcanza ROC AUC 0.812. Implicacion: Es la vara minima: el modelo solo agrega valor en la medida en que la supere.
- **average_precision_naive_baseline** (0.340): La misma regla simple obtiene Average Precision 0.340. Implicacion: La diferencia frente al AP del modelo es su aporte real para priorizar mercados.

## Lectura regional

La region con mayor numero de oportunidades en el ranking actual es **Otras regiones**, con 29 mercados priorizados y una probabilidad promedio de 0.945.
