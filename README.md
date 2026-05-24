# Sistema de Inteligencia de Mercados para Agroexportacion en Ecuador

Repositorio tecnico del proyecto CAPSTONE / MBD:

**"Sistema de Inteligencia de Mercados basado en Aprendizaje No Supervisado para la Identificacion de Oportunidades de Agroexportacion en Ecuador"**

## 1. Objetivo del proyecto

El proyecto busca conectar la **oferta agropecuaria del Ecuador** con la **demanda internacional** para identificar oportunidades potenciales de exportacion. Para ello se integran:

- datos de produccion agropecuaria del **INEC ESPAC**
- datos de comercio internacional de **BACI (CEPII)**
- un cruce metodologico entre productos nacionales y codigos **HS6**
- tecnicas de **aprendizaje no supervisado** y **modelado predictivo**

El sistema final combina:

- analisis descriptivo de la oferta y la demanda
- clustering de mercados internacionales
- ranking de oportunidades comerciales
- un componente predictivo para priorizar mercados futuros
- salidas graficas y tablas para Power BI e informe academico

## 2. Estructura del repositorio

- `data/`
  - `processed/`: bases transformadas y listas para analisis
  - `raw/`: bases intermedias o descargadas
  - `templates/`: catalogos y tablas de mapeo
  - `wits/`: tablas compatibles con el pipeline historico
- `src/`: scripts y modulos Python del proyecto
- `notebooks/`: notebooks del flujo original
- `outputs/`: graficos, rankings y tablas de salida
- `resultados_modelo/`: resultados del analisis del modelo estadistico
- `interpretacion_resultados/`: tablas y graficos interpretativos para el informe
- `powerbi/`: modelo, DAX y documentos de dashboard
- `docs/`: documentacion metodologica adicional

## 3. Flujo metodologico general

1. Limpieza de datos INEC.
2. Estandarizacion de formatos y columnas.
3. Cruce producto INEC -> HS6.
4. Integracion con comercio internacional.
5. Construccion de variables analiticas.
6. Segmentacion de mercados con PCA + K-Means.
7. Construccion de rankings de oportunidad.
8. Reformulacion predictiva como clasificacion supervisada de oportunidades futuras.
9. Exportacion de tablas, graficos e insumos para Power BI.

## 4. Fuentes de datos utilizadas

### 4.1 INEC ESPAC

Fuente oficial ecuatoriana para produccion agropecuaria.

Variables principales usadas:

- producto agricola
- produccion en toneladas metricas
- superficie cultivada
- ventas
- anio

### 4.2 BACI (CEPII)

Fuente internacional de comercio bilateral armonizado, usada como reemplazo del componente de comercio de WITS debido a mayor robustez operativa para este proyecto.

Variables principales usadas:

- importaciones por pais y producto
- flujos comerciales bilaterales
- codigos HS6
- cobertura internacional

### 4.3 WITS

WITS se utilizo originalmente como referencia conceptual y para la capa de aranceles / compatibilidad historica del pipeline. Sin embargo, para la base de comercio final del proyecto se privilegio BACI porque:

- la descarga via API publica de Comtrade/WITS fue limitada
- BACI permitio una base mas consistente y amplia para comercio bilateral
- el pipeline quedo mas estable con una sola fuente de trade

## 5. Justificaciones metodologicas clave

### 5.1 Por que se uso clustering

El clustering se utilizo para **segmentar mercados internacionales en grupos homogeneos**, con base en variables como:

- demanda internacional
- crecimiento de importaciones
- participacion de Ecuador
- brecha de presencia ecuatoriana
- oferta exportable nacional

El objetivo no fue predecir directamente, sino **identificar patrones estructurales** y clasificar mercados en perfiles estrategicos.

### 5.2 Por que se uso K-Means

K-Means fue seleccionado como algoritmo principal de clustering por:

- interpretabilidad
- facilidad de visualizacion
- compatibilidad con PCA
- utilidad para agrupar mercados similares en un espacio reducido

En el proyecto se aplico sobre variables estandarizadas y, en las visualizaciones principales, sobre componentes obtenidas por PCA.

### 5.3 Por que se aplico PCA

PCA se utilizo para:

- reducir dimensionalidad
- eliminar parte de la redundancia entre variables
- facilitar la visualizacion bidimensional de clusters
- mejorar la interpretacion grafica del espacio de mercados

### 5.4 Por que no se mantuvo solo regresion para la parte predictiva

Se probaron modelos de regresion para `import_value_usd`, pero la formulacion mas coherente con el negocio fue una **clasificacion supervisada de mercado atractivo futuro**, porque el problema central no era estimar solo el tamano del mercado sino detectar:

- alta demanda futura
- baja presencia relativa de Ecuador

La salida final del modelo predictivo es una **probabilidad de oportunidad**, util para ranking comercial.

### 5.5 Por que el cruce INEC -> HS6 fue parcial

No todos los productos del INEC pudieron vincularse de forma defendible a un codigo HS6. Las razones principales fueron:

- INEC clasifica desde una logica agroproductiva
- HS6 clasifica desde una logica aduanera y comercial
- muchos productos no tienen correspondencia 1 a 1
- forzar equivalencias habria introducido sesgos metodologicos

Por ello, se conservaron solo los cruces suficientemente claros, trazables y academicamente defendibles.

### 5.6 Por que se trabajo con un subconjunto de productos estrategicos

El proyecto priorizo productos con:

- relevancia agroexportadora
- disponibilidad en BACI
- cruce robusto con HS6
- interpretacion comercial clara

Esto permitio construir un sistema mas consistente, aunque no exhaustivo para todos los productos agropecuarios del Ecuador.

## 6. Confiabilidad y limitaciones de la base de datos

### Confiabilidad

Las fuentes utilizadas pueden considerarse **confiables y apropiadas** para fines analiticos:

- INEC por su caracter oficial nacional
- BACI por su uso extendido en investigacion economica y comercial

### Limitaciones detectadas

El proyecto no trabaja con una base "libre de sesgos" ni completamente exhaustiva. Se identificaron limitaciones reales:

- encabezados y formatos inconsistentes en los CSV de INEC
- formatos numericos mixtos entre anios
- cruce parcial entre productos INEC y HS6
- faltantes en `import_growth_3y` por profundidad temporal limitada
- `export_value_usd` sin uso efectivo en la base analitica final
- aranceles observados no disponibles directamente en BACI

Por tanto, los resultados deben interpretarse como evidencia analitica robusta, pero no como representacion perfecta del universo agroexportador.

## 7. Bases principales del repositorio

### Bases procesadas mas importantes

- `data/processed/analytic_base.csv`
- `data/processed/dataset_clustered.csv`
- `data/processed/predictive_supervised_base.csv`
- `data/processed/inec_supply_t2_t6.csv`
- `data/raw/baci_filtered_flows.csv`
- `data/wits/wits_trade.csv`
- `data/wits/wits_tariff.csv`

### Catalogos y cruces

- `data/templates/crosswalk_producto_inec_hs6.csv`
- `data/templates/dim_product_hs6.csv`
- `data/templates/dim_country_iso3.csv`

## 8. Scripts principales

### ETL y datos

- `src/etl_inec.py`
- `src/etl_wits.py`
- `src/baci_ingest.py`
- `src/comtrade_downloader.py`
- `src/baci_tariff_proxy.py`
- `src/pipeline.py`

### Modelado y analitica

- `src/modeling.py`
- `src/features.py`
- `src/predictive_opportunity_model.py`
- `src/generate_statistical_model_results.py`
- `src/generate_interpretation_results.py`
- `src/create_pca_kmeans_capstone.py`

### Visualizaciones

- `src/create_agro_trade_visual.py`
- `src/create_importers_visual.py`
- `src/create_production_variation_visual.py`

## 9. Notebooks

- `notebooks/01_ingesta_limpieza.ipynb`
- `notebooks/02_modelado_clusters.ipynb`
- `notebooks/03_dashboard_dataset.ipynb`

## 10. Resultados generados

### Analisis descriptivo

- graficos de produccion por producto
- graficos de importadores y exportadores
- visualizaciones de variacion anual
- clustering PCA + K-Means

### Analisis predictivo

- matriz de confusion
- curva ROC
- curva Precision-Recall
- importancia de variables
- ranking de oportunidades futuras
- interpretaciones por region y por mercado

## 11. Reproduccion rapida

Instalacion:

```bash
pip install -r requirements.txt
```

### Pipeline principal

```python
from src.pipeline import run_end_to_end

summary = run_end_to_end(
    use_baci_trade=True,
    use_baci_tariff_proxy=True,
)
print(summary)
```

### Modelo predictivo

```bash
py -3 -m src.predictive_opportunity_model
```

### Resultados del modelo estadistico

```bash
py -3 -m src.generate_statistical_model_results
```

### Interpretacion de resultados

```bash
py -3 -m src.generate_interpretation_results
```

### Grafico PCA + K-Means CAPSTONE

```bash
py -3 -m src.create_pca_kmeans_capstone
```

## 12. Dashboard Power BI

La carpeta `powerbi/` incluye:

- modelo estrella
- medidas DAX
- layout de paginas
- consultas Power Query
- checklist de implementacion
- tema visual del dashboard

Archivos clave:

- `powerbi/README_POWERBI.md`
- `powerbi/modelo_estrella.md`
- `powerbi/dax_measures.md`
- `powerbi/power_query_m.md`
- `powerbi/layout_paginas.md`
- `powerbi/checklist_implementacion.md`
- `powerbi/theme_agroexportacion.json`

## 13. Estado actual del repositorio

Este repositorio contiene:

- codigo fuente
- notebooks
- bases procesadas
- resultados analiticos
- graficos e insumos de interpretacion

Su objetivo es **demostrar integralmente el trabajo tecnico desarrollado** en el proyecto, incluyendo la trazabilidad entre datos, metodos, resultados y visualizaciones.

