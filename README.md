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

### 5.4 Formulacion predictiva y por que se cambio el target

La regresion de `import_value_usd` de t+1 tiene R2 alto (~0,86), pero una regla ingenua ("la demanda de t+1 es igual a la de t") obtiene exactamente el mismo R2: el tamano de un mercado casi no cambia de un anio a otro.

La primera clasificacion ("mercado atractivo futuro": importaciones de t+1 en el top 25% del HS6 y baja presencia de Ecuador) tenia el mismo problema. El 94% de los positivos de t+1 ya estaban en el top 25% en t, y ordenar por importaciones actuales ya daba ROC AUC 0,95. El AUC de 0,97 del Random Forest solo mejoraba esa regla en 0,02.

Por eso el target principal pasa a ser:

- `target_ecuador_share_gain_t1` = 1 si la cuota de Ecuador en el mercado (pais, HS6) sube mas de 0,1 puntos porcentuales entre t y t+1, en mercados con importaciones >= 1 M USD en t.

Mide si Ecuador gana traccion en el mercado, que es lo mas cercano a un nicho aprovechable. El target original se mantiene como referencia. Cada target se reporta siempre junto a su regla ingenua (`naive_baseline__*` en `outputs/predictive_model_comparison.csv`), para que se vea cuanto aporta el modelo.

Resultados en el anio de prueba 2023 (un solo anio, 400 mercados, 15% positivos):

| Target | Regla ingenua (AUC / AP) | Random Forest (AUC / AP) |
|---|---|---|
| Ecuador gana cuota en t+1 (principal) | 0,81 / 0,34 | 0,86 / 0,47 |
| Mercado grande y poco atendido en t+1 (referencia) | 0,95 / 0,89 | 0,97 / 0,89 |

Limitaciones: hay un solo anio de prueba, y el ranking de 2024 queda dominado por cacao y banano, que son los productos donde Ecuador gano cuota en los anios de entrenamiento. Conviene leerlo por producto (`rank_within_hs6`).

La salida final del modelo predictivo es una **probabilidad de que Ecuador gane cuota**, que sirve para priorizar mercados.

### 5.4.1 Ranking de oportunidades (opportunity_score)

- `import_growth_3y` solo se calcula si el mercado importaba >= 100.000 USD en el anio base, y se recorta a los percentiles 1-99. Antes, Sri Lanka cacao (6 USD en 2021 -> 113.613 USD en 2024) aparecia con un crecimiento de x18.934 y ocupaba el puesto 1.
- Los z-scores se calculan dentro de cada HS6, y el crecimiento en escala log(1+g). Asi el cafe de EE.UU. ya no domina el ranking solo por escala.
- `ranking_oportunidades_exportacion.csv` usa solo el ultimo anio y deja una fila por pais-producto. Antes, el mismo par aparecia hasta 4 veces.

### 5.4.2 Serie 2017-2024 y validacion con varios anios

La base de comercio se amplio a 2017-2024 con el mismo archivo `BACI_HS17_V202601` (los anios 2021-2024 coinciden exactamente con la version anterior). La oferta INEC sigue cubriendo solo 2021-2024.

Con la serie larga, el modelo se valida con origen movil: para cada anio de prueba entre 2019 y 2023 se entrena solo con los anios anteriores (`outputs/predictive_backtest_by_year.csv` y `outputs/predictive_backtest_summary.csv`).

| Target (promedio 2019-2023) | Regla ingenua AUC / AP | Random Forest AUC / AP |
|---|---|---|
| Ecuador gana cuota en t+1 | 0,85 / 0,45 | 0,88 / 0,52 |
| Mercado grande y poco atendido en t+1 | 0,96 / 0,92 | 0,98 / 0,93 |

### 5.4.3 Modelo gravitacional y potencial exportador

`src/gravity_potential_model.py` estima, para cada HS6 y cada anio, un modelo gravitacional por PPML con todos los exportadores del mundo, efectos fijos de exportador y de importador, distancia, frontera comun e idioma comun. El flujo predicho de Ecuador hacia cada pais es su potencial. La diferencia entre ese potencial y lo que realmente exporta es la brecha (`outputs/gravity_export_potential.csv`, promedio 2022-2024, mercados con potencial >= 1 M USD).

- Los efectos fijos hacen que el potencial reparta la capacidad exportadora actual de Ecuador entre mercados. Por eso senala a donde vender lo que ya produce, no que productos nuevos producir.
- En el backtest, una brecha grande no anticipa que Ecuador gane cuota al anio siguiente (los mercados donde ya esta por encima de su potencial son los que siguen creciendo). La brecha debe leerse como un indicador estrategico de mediano plazo, no como un pronostico de un anio.
- Las covariables (`data/templates/country_geo.csv`) son aproximadas: la distancia se mide entre capitales y no se incluyen acuerdos comerciales. Con la base Gravity del CEPII en `data/external/` mejorarian.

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

### Rutas de datos

Las rutas se calculan desde la carpeta del repositorio (`src/config.py`), asi que no hace falta editarlas. Los datos externos que no estan en el repo (tabulados INEC y el zip de BACI) se buscan en `data/external/`. Tambien se pueden indicar con variables de entorno:

```bash
# Windows (PowerShell)
$env:AGRO_INEC_DIR = "C:/ruta/a/INEC"
$env:AGRO_BACI_ZIP_PATH = "C:/ruta/a/BACI_HS17_V202601.zip"
```

Si las carpetas INEC no estan disponibles, el pipeline reutiliza `data/processed/inec_supply_t2_t6.csv`.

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

### Modelo gravitacional (potencial exportador)

```bash
py -3 -m src.gravity_potential_model
```

### Grafico PCA + K-Means CAPSTONE

```bash
py -3 -m src.create_pca_kmeans_capstone
```

## 12. Dashboard Power BI

El dashboard está en `powerbi/dashboard/Agroexportacion.pbip` (proyecto de Power BI Desktop en texto:
modelo TMDL + informe PBIR). Tiene 5 páginas: resumen ejecutivo, matriz de nichos, mapa de destinos,
tendencias y confiabilidad del modelo.

```bash
python -m src.export_powerbi_dashboard   # tablas del modelo -> powerbi/datos/*.csv
python -m src.build_powerbi_project      # proyecto .pbip apuntando a tu carpeta local
```

Guía paso a paso y definición de nichos: [`powerbi/GUIA_DASHBOARD.md`](powerbi/GUIA_DASHBOARD.md).
El kit original (`modelo_estrella.md`, `dax_measures.md`, etc.) queda como referencia histórica.

## 12b. Mapa de producción y exportación

`mapa/mapa_productos_ecuador.html` es un HTML autocontenido. Muestra la producción por provincia (ESPAC 2025) y los destinos de exportación (BACI) de cada cultivo. Se regenera con `python src/build_mapa_productos.py`.

**Correspondencia cultivo ESPAC ↔ HS6** (`data/templates/correspondencia_espac_hs6.csv`): vincula cada cultivo con sus códigos de exportación, en fresco y procesados (p. ej. cacao → 1801-1806, café → 0901 y 2101, arroz → 1006.10-1006.40, palma → 1511). Cada fila trae:

- el factor a equivalente primario (ICCO, ICO, FAO *Technical Conversion Factors*);
- el nivel de confianza;
- si se suma o no en el mapa (los coproductos no se suman, para no contar dos veces).

Los códigos FCL de FAO se pusieron de memoria y hay que verificarlos en FAOSTAT antes de usarlos en un cruce.

Para cargar todos esos códigos desde el zip de BACI sin tocar la base del modelo:

```bash
python src/baci_ingest.py --baci-root <carpeta BACI> --start-year 2017 --end-year 2024 \
  --hs6-desde-correspondencia data/templates/correspondencia_espac_hs6.csv \
  --solo-exportador 218 --sin-tabla-trade \
  --output-flows data/raw/baci_flujos_ecuador_correspondencia.csv
```

Si ese archivo existe, el mapa lo usa en lugar de `baci_filtered_flows.csv`. Además conserva la cantidad (`q`, en toneladas), con lo que se calculan las toneladas en equivalente de cultivo.

**Cultivos sin código HS6 propio** (maracuyá, tomate de árbol, brócoli congelado, mango): en el HS6 internacional van mezclados con otros productos. En cambio, la NANDINA de 10 dígitos de Ecuador sí los separa (`data/templates/correspondencia_espac_nandina.csv`). Para verlos en el mapa mundial hay que bajar del Banco Central del Ecuador las exportaciones por subpartida y país, dejar el archivo en `data/raw/bce/` (formato en `data/raw/bce/README.md`) y volver a correr `python src/build_mapa_productos.py`. Los cultivos que no tienen código propio en ninguna fuente muestran solo el mapa de provincias.

## 13. Estado actual del repositorio

Este repositorio contiene:

- codigo fuente
- notebooks
- bases procesadas
- resultados analiticos
- graficos e insumos de interpretacion

Su objetivo es **demostrar integralmente el trabajo tecnico desarrollado** en el proyecto, incluyendo la trazabilidad entre datos, metodos, resultados y visualizaciones.

