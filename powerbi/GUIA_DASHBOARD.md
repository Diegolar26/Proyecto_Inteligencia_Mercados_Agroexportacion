# Dashboard de Power BI: nichos de agroexportación de Ecuador

El dashboard es un **proyecto de Power BI (.pbip)**. Es el formato abierto de Power BI Desktop: el modelo
(tablas, relaciones, medidas DAX) y las páginas están guardados como texto en
`powerbi/dashboard/`, así que se puede versionar en Git. Se abre igual que un `.pbix` y, si quieres,
desde Desktop lo guardas como `.pbix` con *Archivo → Guardar como*.

## 1. Abrirlo (5 minutos)

**Requisito:** Power BI Desktop actualizado (2025 o posterior). Si es más antiguo, activa
*Archivo → Opciones → Características en versión preliminar → "Power BI Project (.pbip)"* y
*"Store reports using enhanced metadata format (PBIR)"*.

1. Actualiza tu copia del repo (`git pull`).
2. En la raíz del repo ejecuta:

   ```bash
   python -m src.build_powerbi_project
   ```

   Esto escribe en el modelo la ruta real de `powerbi/datos/` en tu computador (Power Query
   necesita una ruta absoluta). No modifica los datos.
3. Abre `powerbi/dashboard/Agroexportacion.pbip` con doble clic.
4. Si aparece un aviso amarillo de "cambios pendientes" o las visuales salen vacías, pulsa
   **Inicio → Actualizar**.
5. Si Desktop ofrece **"Actualizar mapas" (Azure Maps)**, acepta: los mapas clásicos de Bing se
   están retirando.

**Alternativa sin Python:** abre el `.pbip`, ve a *Inicio → Transformar datos → Editar parámetros*,
pon en **CarpetaDatos** la ruta completa de `powerbi\datos\` (terminada en `\`), acepta y pulsa
*Actualizar*.

**Si los mapas salen en blanco:** *Archivo → Opciones → Seguridad → "Usar elementos visuales de
mapa y de mapa coroplético"* debe estar activado.

## 2. Qué muestra cada página

| Página | Pregunta que responde | Visuales |
|---|---|---|
| 1. Resumen ejecutivo | ¿Cuánto exporta Ecuador, a cuántos mercados y dónde están los mejores nichos? | 5 KPIs, exportaciones por año y producto, top 10 destinos, ranking de nichos |
| 2. Matriz de nichos | ¿Qué mercados combinan impulso (el modelo espera que Ecuador gane cuota) y espacio por capturar? | Dispersión probabilidad vs % del potencial realizado, brecha por segmento, tabla de detalle |
| 3. Mapa de destinos | ¿Dónde vende hoy Ecuador y dónde está el dinero sin capturar? | Dos mapas de burbujas: exportaciones vs brecha gravitacional |
| 4. Tendencias | ¿Cómo evoluciona la demanda mundial, la cuota de Ecuador y la producción nacional? | Importaciones mundiales, cuota, producción ESPAC, mercados de mayor crecimiento |
| 5. Confiabilidad del modelo | ¿Cuánto confiar en las probabilidades? | AUC del Random Forest vs la regla ingenua por año de prueba |

El segmentador **Producto** está sincronizado entre páginas. La barra superior tiene un navegador de
páginas (en Power BI Desktop se usa con **Ctrl + clic**; en el servicio, con clic normal).

### Estilo visual

Fondo gris verdoso, tarjetas blancas sin borde, títulos en negrita y KPIs con etiqueta pequeña en
mayúsculas y un mini gráfico debajo. Colores fijos por producto (banano verde, cacao violeta,
café ámbar, aguacate azul, arroz rosa) y una rampa de verdes para los segmentos (más oscuro = más
prioritario); el rojo solo marca pérdidas de cuota. El tema está en
`Agroexportacion.Report/StaticResources/RegisteredResources/TemaAgroexportacion.json` y se genera
desde `tema()` en `src/build_powerbi_project.py`.

### Valores de control (todos los productos, sin filtros)

Si ves estos números, el modelo cargó bien:

- Exportaciones 2024: **≈ 7.05 mil millones USD** (+24 % frente a 2023)
- Cuota de Ecuador en el mundo (5 productos): **≈ 9 %**
- Mercados atendidos en 2024: **93**
- Nichos prioritarios: **35**, con una brecha de **≈ 1.13 mil millones USD**
- AUC Random Forest **0.884** vs regla ingenua **0.852** (mejora +0.032)

## 3. Cómo se define un "nicho"

Para cada par país-producto con importaciones ≥ 1 M USD en 2024:

- **Probabilidad de ganar cuota**: Random Forest que predice si Ecuador gana más de 0,1 pp de cuota
  al año siguiente (entrenado con 2017-2023, aplicado a 2024 → 2025).
- **% del potencial realizado**: exportaciones de Ecuador / potencial del modelo gravitacional PPML
  (lo que vendería un exportador típico con la capacidad de Ecuador, dada distancia, frontera e idioma).

| Segmento | Regla |
|---|---|
| Nicho prioritario | probabilidad ≥ 50 % y realizado < 50 % del potencial |
| Consolidar | probabilidad ≥ 50 % y realizado ≥ 50 % |
| Potencial latente | probabilidad < 50 % y realizado < 25 % |
| Monitorear | el resto |

**Puntaje de nicho** = 100 × probabilidad × (1 − % realizado). Sirve para ordenar; no es una
predicción de ventas. Los umbrales (50 % / 25 %) son una decisión de criterio y se pueden cambiar en
`src/export_powerbi_dashboard.py`.

## 4. Actualizar los datos

```bash
python -m src.export_powerbi_dashboard   # regenera powerbi/datos/*.csv desde el pipeline
python -m src.build_powerbi_project      # regenera el proyecto .pbip (con tu ruta local)
```

Después, en Power BI Desktop: **Inicio → Actualizar**.

> Antes de hacer commit, regenera con `python -m src.build_powerbi_project --ruta-generica` para no
> subir tu ruta personal. Si editas páginas a mano en Desktop y luego corres
> `build_powerbi_project`, el script **reemplaza** las páginas: guarda primero una copia o deja de usar
> el script para el informe.

## 5. Tablas del modelo

| Tabla | Filas | Origen |
|---|---|---|
| DimPais | 226 | `data/templates/country_geo.csv` + nombres en español de Natural Earth |
| DimProducto | 5 | banano, cacao, café verde, aguacate, arroz |
| DimAnio | 9 | 2017-2025 |
| DimSegmento | 4 | segmentos de nicho |
| FactComercio | 7 402 | `data/processed/analytic_base.csv` (BACI 2017-2024) |
| FactNichos | 397 | modelo de cuota + `gravity_ecuador_potential_panel.csv` (2024) |
| FactBacktest | 15 | `outputs/predictive_backtest_by_year.csv` |
| FactProduccion | 25 | INEC ESPAC 2021-2024 + 2025 |
| Medidas | – | 34 medidas DAX en carpetas Comercio, Nichos, Modelo y Producción |

## 6. Límites que conviene decir en la presentación

- Solo 5 productos tradicionales; los no tradicionales aún no están en la base BACI del repo.
- Aranceles: no hay datos observados (todos 0), así que no entran ni en el modelo ni en el potencial.
- El potencial gravitacional no incluye acuerdos comerciales ni requisitos sanitarios.
- Banano: ESPAC cambió la serie en 2024 (antes solo "banano de exportación").
