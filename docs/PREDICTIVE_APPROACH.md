# Enfoque Predictivo Recomendado

## Diagnostico del dataset real

- Archivo principal: `data/processed/analytic_base.csv`
- Tamaño actual: 3,822 filas x 16 columnas
- Cobertura temporal: 2021-2024
- Productos HS6: 5
- Países importadores: 226
- Restricciones relevantes:
  - solo 4 años, lo que limita forecasting clásico por serie temporal
  - `tariff_mfn` y `tariff_pref_ecuador` son proxies BACI en cero
  - `import_growth_3y` tiene alta proporción de faltantes por la longitud temporal

## Enfoques comparados

### 1. Regresión directa de `import_value_usd`

- Target: `import_value_usd`
- Ventaja: interpreta tamaño de mercado
- Limitación: no traduce directamente oportunidad exportadora y suele sufrir por fuerte asimetría y heterogeneidad entre mercados
- Conclusión: útil como benchmark, no como enfoque central

### 2. Regresión de demanda futura

- Target: `log1p(import_value_usd_{t+1})`
- Ventaja: mejor comportamiento estadístico que la regresión directa y anticipa demanda futura
- Limitación: un mercado grande no necesariamente es una nueva oportunidad si Ecuador ya tiene alta presencia
- Conclusión: enfoque secundario valioso, pero no el más alineado al problema de negocio

### 3. Clasificación de mercado atractivo futuro

- Target: `1` si en `t+1` el mercado:
  - queda en el percentil superior de importaciones dentro de su HS6, y
  - mantiene alta brecha de presencia de Ecuador (`presence_gap`)
- Ventaja: alinea directamente predicción y problema de negocio
- Limitación: requiere definir la etiqueta a partir de reglas de negocio
- Conclusión: enfoque principal recomendado

### 4. Scoring predictivo de oportunidad

- Target: probabilidad predicha del modelo de clasificación
- Ventaja: permite ranking continuo para priorización comercial
- Limitación: depende de la calidad de la etiqueta supervisada
- Conclusión: excelente salida operativa del enfoque 3

## Recomendacion final

Se recomienda usar una **clasificación supervisada de mercado atractivo futuro** y convertir la probabilidad predicha en un **score predictivo de oportunidad**.

Razones:

- complementa naturalmente el clustering descriptivo ya desarrollado
- responde mejor al problema de negocio que una regresión pura
- evita depender de un forecasting temporal largo, inviable con solo 4 años
- produce una salida accionable para ranking y dashboard

## Texto breve sugerido para el informe

> Dado que el objetivo del proyecto no es únicamente estimar el tamaño de mercado, sino identificar oportunidades de agroexportación para Ecuador, se reformuló el componente predictivo como un problema de clasificación supervisada. En lugar de predecir directamente el valor de importaciones, se definió una etiqueta de “mercado atractivo futuro” basada en la combinación de alta demanda futura y baja presencia relativa de Ecuador. Esta formulación mantiene coherencia con la lógica de inteligencia de mercados, complementa el análisis descriptivo basado en clustering y produce una probabilidad predicha interpretable como score de oportunidad comercial.
