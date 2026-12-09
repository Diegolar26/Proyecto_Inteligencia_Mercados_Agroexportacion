"""Genera el proyecto de Power BI (formato PBIP: modelo TMDL + informe PBIR).

Salida: powerbi/dashboard/
    Agroexportacion.pbip                <- el archivo que se abre con Power BI Desktop
    Agroexportacion.SemanticModel/      <- modelo de datos (tablas, relaciones, medidas DAX)
    Agroexportacion.Report/             <- páginas y visuales

Los datos se leen de powerbi/datos/*.csv (los genera src/export_powerbi_dashboard.py).
Power Query necesita una ruta absoluta, así que el modelo usa el parámetro
CarpetaDatos. Al correr este script en tu computador, el parámetro queda apuntando
a la carpeta powerbi/datos de tu copia del repo:

    python -m src.build_powerbi_project

Para el repo (sin rutas personales) se genera con --ruta-generica.
Los identificadores son deterministas (uuid5), así que regenerar no ensucia el diff.
"""

from __future__ import annotations

import argparse
import json
import shutil
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATOS = ROOT / "powerbi" / "datos"
SALIDA = ROOT / "powerbi" / "dashboard"
NOMBRE = "Agroexportacion"
RUTA_GENERICA = "C:\\CAMBIAR\\Proyecto_Inteligencia_Mercados_Agroexportacion\\powerbi\\datos\\"

NS = uuid.UUID("6f0c1c1e-2b7a-4c55-9a51-0e5c7a3b9d10")
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric"
TEMA = "TemaAgroexportacion.json"


def gid(*partes: str) -> str:
    return str(uuid.uuid5(NS, "|".join(partes)))


def vid(*partes: str) -> str:
    """Nombre corto (20 hex) para páginas y visuales."""
    return uuid.uuid5(NS, "|".join(partes)).hex[:20]


# =============================================================================
# Modelo semántico (TMDL)
# =============================================================================
# columna: (nombre, tipo_tmdl, tipo_m, extras)
TABLAS = {
    "DimPais": {
        "csv": "dim_pais.csv",
        "desc": "Países importadores (BACI) con nombre en español, región y coordenadas de la capital.",
        "cols": [
            ("iso3", "string", "type text", {}),
            ("pais", "string", "type text", {"dataCategory": "Country"}),
            ("pais_en", "string", "type text", {"isHidden": True}),
            ("region", "string", "type text", {}),
            ("subregion", "string", "type text", {}),
            ("lat", "double", "type number", {"dataCategory": "Latitude", "summarizeBy": "none"}),
            ("lon", "double", "type number", {"dataCategory": "Longitude", "summarizeBy": "none"}),
        ],
    },
    "DimProducto": {
        "csv": "dim_producto.csv",
        "desc": "Los cinco productos HS6 del análisis.",
        "cols": [
            ("hs6", "string", "type text", {}),
            ("producto", "string", "type text", {"sortByColumn": "orden_producto"}),
            ("descripcion_hs6", "string", "type text", {}),
            ("producto_espac", "string", "type text", {"isHidden": True}),
            ("orden_producto", "int64", "Int64.Type", {"isHidden": True, "summarizeBy": "none"}),
        ],
    },
    "DimAnio": {
        "csv": "dim_anio.csv",
        "desc": "Años 2017-2025.",
        "cols": [("anio", "int64", "Int64.Type", {"summarizeBy": "none", "formatString": "0"})],
    },
    "DimSegmento": {
        "csv": "dim_segmento.csv",
        "desc": "Segmentos de nicho (probabilidad de ganar cuota x brecha de potencial).",
        "cols": [
            ("segmento", "string", "type text", {"sortByColumn": "orden_segmento"}),
            ("orden_segmento", "int64", "Int64.Type", {"isHidden": True, "summarizeBy": "none"}),
            ("descripcion_segmento", "string", "type text", {}),
        ],
    },
    "FactComercio": {
        "csv": "fact_comercio.csv",
        "desc": "BACI 2017-2024: importaciones de cada mercado y exportaciones de Ecuador por producto.",
        "cols": [
            ("anio", "int64", "Int64.Type", {"isHidden": True, "summarizeBy": "none"}),
            ("iso3", "string", "type text", {"isHidden": True}),
            ("hs6", "string", "type text", {"isHidden": True}),
            ("importaciones_usd", "double", "type number", {"formatString": "#,0"}),
            ("exportaciones_ecuador_usd", "double", "type number", {"formatString": "#,0"}),
            ("cuota_ecuador", "double", "type number", {"formatString": "0.0%", "summarizeBy": "none"}),
            ("hhi_importadores", "double", "type number", {"isHidden": True, "summarizeBy": "none"}),
        ],
    },
    "FactNichos": {
        "csv": "fact_nichos_2024.csv",
        "desc": "Mercados >= 1 M USD en 2024 con probabilidad de ganar cuota (modelo), potencial gravitacional y segmento.",
        "cols": [
            ("rank_nicho", "int64", "Int64.Type", {"summarizeBy": "none"}),
            ("anio", "int64", "Int64.Type", {"isHidden": True, "summarizeBy": "none"}),
            ("iso3", "string", "type text", {"isHidden": True}),
            ("hs6", "string", "type text", {"isHidden": True}),
            ("mercado", "string", "type text", {}),
            ("segmento", "string", "type text", {"isHidden": True}),
            ("puntaje_nicho", "double", "type number", {"formatString": "0.0", "summarizeBy": "none"}),
            ("prob_ganar_cuota", "double", "type number", {"formatString": "0%", "summarizeBy": "none"}),
            ("importaciones_usd", "double", "type number", {"formatString": "#,0"}),
            ("crecimiento_importaciones_1a", "double", "type number", {"formatString": "0.0%", "summarizeBy": "none"}),
            ("cagr_importaciones_5a", "double", "type number", {"formatString": "0.0%", "summarizeBy": "none"}),
            ("exportaciones_ecuador_usd", "double", "type number", {"formatString": "#,0"}),
            ("cuota_ecuador", "double", "type number", {"formatString": "0.0%", "summarizeBy": "none"}),
            ("cambio_cuota_1a_pp", "double", "type number", {"formatString": "0.00", "summarizeBy": "none"}),
            ("potencial_gravitacional_usd", "double", "type number", {"formatString": "#,0"}),
            ("brecha_potencial_usd", "double", "type number", {"formatString": "#,0"}),
            ("ratio_realizacion", "double", "type number", {"formatString": "0%", "summarizeBy": "none"}),
            ("distancia_km", "double", "type number", {"formatString": "#,0", "summarizeBy": "none"}),
            ("hhi_importadores", "double", "type number", {"isHidden": True, "summarizeBy": "none"}),
        ],
    },
    "FactBacktest": {
        "csv": "fact_backtest.csv",
        "desc": "Backtest 2019-2023 del target 'Ecuador gana cuota en t+1': modelos vs regla ingenua.",
        "cols": [
            ("anio_prueba", "int64", "Int64.Type", {"summarizeBy": "none", "formatString": "0"}),
            ("modelo", "string", "type text", {}),
            ("auc_roc", "double", "type number", {"formatString": "0.000", "summarizeBy": "none"}),
            ("precision_promedio", "double", "type number", {"formatString": "0.000", "summarizeBy": "none"}),
            ("tasa_positivos", "double", "type number", {"formatString": "0.0%", "summarizeBy": "none"}),
            ("n_mercados", "int64", "Int64.Type", {"summarizeBy": "none"}),
        ],
    },
    "FactProduccion": {
        "csv": "fact_produccion.csv",
        "desc": "Producción nacional INEC ESPAC 2021-2025 (toneladas).",
        "cols": [
            ("anio", "int64", "Int64.Type", {"isHidden": True, "summarizeBy": "none"}),
            ("hs6", "string", "type text", {"isHidden": True}),
            ("produccion_tm", "double", "type number", {"formatString": "#,0"}),
            ("nota", "string", "type text", {}),
        ],
    },
}

RELACIONES = [
    ("FactComercio", "iso3", "DimPais", "iso3"),
    ("FactComercio", "hs6", "DimProducto", "hs6"),
    ("FactComercio", "anio", "DimAnio", "anio"),
    ("FactNichos", "iso3", "DimPais", "iso3"),
    ("FactNichos", "hs6", "DimProducto", "hs6"),
    ("FactNichos", "segmento", "DimSegmento", "segmento"),
    ("FactProduccion", "hs6", "DimProducto", "hs6"),
    ("FactProduccion", "anio", "DimAnio", "anio"),
]

# (carpeta, nombre, expresión DAX, formato, descripción)
MEDIDAS = [
    ("Comercio", "Exportaciones Ecuador (USD)", "SUM ( FactComercio[exportaciones_ecuador_usd] )", "#,0",
     "Exportaciones de Ecuador según BACI (valor FOB, USD)."),
    ("Comercio", "Importaciones del mercado (USD)", "SUM ( FactComercio[importaciones_usd] )", "#,0",
     "Importaciones totales del mercado desde todo el mundo."),
    ("Comercio", "Cuota de Ecuador", "DIVIDE ( [Exportaciones Ecuador (USD)], [Importaciones del mercado (USD)] )", "0.0%",
     "Exportaciones de Ecuador / importaciones del mercado."),
    ("Comercio", "Último año con datos", "MAX ( FactComercio[anio] )", "0", "Último año de comercio dentro del filtro."),
    ("Comercio", "Exportaciones último año (USD)",
     "VAR UltimoAnio = [Último año con datos]\nRETURN\n    CALCULATE ( [Exportaciones Ecuador (USD)], FactComercio[anio] = UltimoAnio, REMOVEFILTERS ( DimAnio ) )",
     "#,0", "Exportaciones de Ecuador en el último año del filtro."),
    ("Comercio", "Exportaciones año anterior (USD)",
     "VAR UltimoAnio = [Último año con datos]\nRETURN\n    CALCULATE ( [Exportaciones Ecuador (USD)], FactComercio[anio] = UltimoAnio - 1, REMOVEFILTERS ( DimAnio ) )",
     "#,0", "Exportaciones de Ecuador en el año previo al último."),
    ("Comercio", "Variación anual exportaciones",
     "DIVIDE ( [Exportaciones último año (USD)] - [Exportaciones año anterior (USD)], [Exportaciones año anterior (USD)] )",
     "+0.0%;-0.0%;0.0%", "Crecimiento del último año frente al anterior."),
    ("Comercio", "Cuota mundial último año",
     "VAR UltimoAnio = [Último año con datos]\nRETURN\n    CALCULATE ( [Cuota de Ecuador], FactComercio[anio] = UltimoAnio, REMOVEFILTERS ( DimAnio ) )",
     "0.0%", "Participación de Ecuador en las importaciones mundiales del producto filtrado."),
    ("Comercio", "Mercados atendidos",
     "VAR UltimoAnio = [Último año con datos]\nRETURN\n    COUNTROWS (\n        FILTER (\n            VALUES ( FactComercio[iso3] ),\n            CALCULATE ( [Exportaciones Ecuador (USD)], FactComercio[anio] = UltimoAnio, REMOVEFILTERS ( DimAnio ) ) > 0\n        )\n    )",
     "0", "Países a los que Ecuador exportó algo en el último año."),
    ("Comercio", "Exportaciones top 10 destinos",
     "VAR Valor = [Exportaciones Ecuador (USD)]\nVAR Puesto =\n    RANKX ( ALLSELECTED ( DimPais[pais] ), [Exportaciones Ecuador (USD)], , DESC )\nRETURN\n    IF ( Valor > 0 && Puesto <= 10, Valor )",
     "#,0", "Exportaciones de Ecuador solo para los 10 primeros destinos del filtro."),
    ("Comercio", "Importaciones top 10 mercados de mayor crecimiento",
     "VAR Valor = [CAGR importaciones 5 años]\nVAR Puesto =\n    RANKX ( ALLSELECTED ( DimPais[pais] ), [CAGR importaciones 5 años], , DESC )\nRETURN\n    IF ( NOT ISBLANK ( Valor ) && Puesto <= 10, Valor )",
     "0.0%", "CAGR 2019-2024 solo para los 10 mercados que más crecen (con importaciones >= 1 M USD)."),
    ("Comercio", "Cuota año anterior",
     "VAR UltimoAnio = [Último año con datos]\nRETURN\n    CALCULATE ( [Cuota de Ecuador], FactComercio[anio] = UltimoAnio - 1, REMOVEFILTERS ( DimAnio ) )",
     "0.0%", "Cuota de Ecuador en el año previo al último."),
    ("Comercio", "Cambio de cuota (pp)",
     "( [Cuota mundial último año] - [Cuota año anterior] ) * 100", "+0.00;-0.00;0.00",
     "Cambio de la cuota de Ecuador en el último año, en puntos porcentuales."),
    ("Comercio", "Es top 15 destino",
     "VAR Puesto =\n    RANKX ( ALLSELECTED ( DimPais[pais] ), [Exportaciones último año (USD)], , DESC )\nRETURN\n    [Exportaciones último año (USD)] > 0 && Puesto <= 15",
     "", "Verdadero para los 15 mayores destinos de Ecuador en el último año."),
    ("Comercio", "Ganancia de cuota (pp)",
     "VAR Cambio = [Cambio de cuota (pp)]\nRETURN\n    IF ( [Es top 15 destino] && Cambio > 0, Cambio )",
     "+0.00;-0.00;0.00", "Cambio de cuota positivo (solo 15 mayores destinos)."),
    ("Comercio", "Pérdida de cuota (pp)",
     "VAR Cambio = [Cambio de cuota (pp)]\nRETURN\n    IF ( [Es top 15 destino] && Cambio < 0, Cambio )",
     "+0.00;-0.00;0.00", "Cambio de cuota negativo (solo 15 mayores destinos)."),
    ("Comercio", "Participación en exportaciones",
     "DIVIDE ( [Exportaciones último año (USD)], CALCULATE ( [Exportaciones último año (USD)], ALLSELECTED ( DimProducto ) ) )",
     "0%", "Peso de cada producto en las exportaciones del último año."),
    ("Nichos", "Nichos prioritarios",
     "CALCULATE ( COUNTROWS ( FactNichos ), FactNichos[segmento] = \"Nicho prioritario\" ) + 0", "0",
     "Pares país-producto donde el modelo espera ganancia de cuota y Ecuador vende < 50 % de su potencial."),
    ("Nichos", "Mercados evaluados", "COUNTROWS ( FactNichos )", "0", "Pares país-producto con importaciones >= 1 M USD en 2024."),
    ("Nichos", "Probabilidad de ganar cuota", "AVERAGE ( FactNichos[prob_ganar_cuota] )", "0%",
     "Probabilidad (Random Forest) de que Ecuador gane > 0,1 pp de cuota en 2025."),
    ("Nichos", "Potencial gravitacional (USD)", "SUM ( FactNichos[potencial_gravitacional_usd] )", "#,0",
     "Lo que Ecuador vendería si se comportara como el exportador típico (PPML, 2024)."),
    ("Nichos", "Exportaciones actuales en nichos (USD)", "SUM ( FactNichos[exportaciones_ecuador_usd] )", "#,0",
     "Exportaciones de Ecuador 2024 en los mercados evaluados."),
    ("Nichos", "Brecha de potencial (USD)", "SUM ( FactNichos[brecha_potencial_usd] )", "#,0",
     "Potencial gravitacional menos exportaciones actuales (mínimo 0)."),
    ("Nichos", "Brecha en nichos prioritarios (USD)",
     "CALCULATE ( [Brecha de potencial (USD)], FactNichos[segmento] = \"Nicho prioritario\" )", "#,0",
     "Dinero no capturado en los nichos prioritarios."),
    ("Nichos", "Realización del potencial",
     "DIVIDE ( [Exportaciones actuales en nichos (USD)], [Potencial gravitacional (USD)] )", "0%",
     "Exportaciones actuales / potencial gravitacional."),
    ("Nichos", "Tamaño del mercado 2024 (USD)", "SUM ( FactNichos[importaciones_usd] )", "#,0",
     "Importaciones 2024 del mercado."),
    ("Nichos", "CAGR importaciones 5 años", "AVERAGE ( FactNichos[cagr_importaciones_5a] )", "0.0%",
     "Crecimiento anual compuesto 2019-2024 de las importaciones del mercado (base mínima 100 mil USD)."),
    ("Nichos", "Puntaje de nicho", "MAX ( FactNichos[puntaje_nicho] )", "0.0",
     "100 x probabilidad x (1 - realización). Heurístico para ordenar, no una predicción."),
    ("Modelo", "AUC Random Forest",
     "CALCULATE ( AVERAGE ( FactBacktest[auc_roc] ), FactBacktest[modelo] = \"Random Forest\" )", "0.000",
     "AUC-ROC promedio del backtest 2019-2023."),
    ("Modelo", "AUC regla ingenua",
     "CALCULATE ( AVERAGE ( FactBacktest[auc_roc] ), FactBacktest[modelo] = \"Regla ingenua (cuota actual)\" )", "0.000",
     "AUC-ROC de ordenar por la cuota actual, sin modelo."),
    ("Modelo", "Mejora del modelo vs regla ingenua", "[AUC Random Forest] - [AUC regla ingenua]", "+0.000;-0.000;0.000",
     "Lo que el modelo aporta sobre la regla ingenua (puntos de AUC)."),
    ("Modelo", "AUC-ROC", "AVERAGE ( FactBacktest[auc_roc] )", "0.000", "AUC-ROC del backtest."),
    ("Modelo", "Precisión promedio", "AVERAGE ( FactBacktest[precision_promedio] )", "0.000", "Average precision del backtest."),
    ("Producción", "Producción (t)", "SUM ( FactProduccion[produccion_tm] )", "#,0", "Producción nacional INEC ESPAC."),
]


def tmdl_nombre(n: str) -> str:
    return n if n.replace("_", "").isalnum() and n.isascii() else "'" + n.replace("'", "''") + "'"


def tmdl_tabla(nombre: str, t: dict) -> str:
    L = [f"/// {t['desc']}", f"table {nombre}", f"\tlineageTag: {gid('t', nombre)}", ""]
    for c, tipo, _, ex in t["cols"]:
        L.append(f"\tcolumn {c}")
        L.append(f"\t\tdataType: {tipo}")
        if ex.get("isHidden"):
            L.append("\t\tisHidden")
        if ex.get("formatString"):
            L.append(f"\t\tformatString: {ex['formatString']}")
        L.append(f"\t\tlineageTag: {gid('c', nombre, c)}")
        if ex.get("dataCategory"):
            L.append(f"\t\tdataCategory: {ex['dataCategory']}")
        resumen = ex.get("summarizeBy", "sum" if tipo in ("double", "int64") else "none")
        L.append(f"\t\tsummarizeBy: {resumen}")
        L.append(f"\t\tsourceColumn: {c}")
        if ex.get("sortByColumn"):
            L.append(f"\t\tsortByColumn: {ex['sortByColumn']}")
        L.append("")
        L.append("\t\tannotation SummarizationSetBy = User")
        L.append("")
    tipos = ", ".join(f'{{"{c}", {m}}}' for c, _, m, _ in t["cols"])
    L += [
        f"\tpartition {nombre} = m",
        "\t\tmode: import",
        "\t\tsource =",
        "\t\t\t\tlet",
        f'\t\t\t\t    Origen = Csv.Document(File.Contents(CarpetaDatos & "{t["csv"]}"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
        "\t\t\t\t    Encabezados = Table.PromoteHeaders(Origen, [PromoteAllScalars = true]),",
        f'\t\t\t\t    Tipos = Table.TransformColumnTypes(Encabezados, {{{tipos}}}, "en-US")',
        "\t\t\t\tin",
        "\t\t\t\t    Tipos",
        "",
    ]
    return "\n".join(L)


def tmdl_medidas() -> str:
    L = ["/// Tabla solo para agrupar las medidas DAX del dashboard.", "table Medidas", f"\tlineageTag: {gid('t', 'Medidas')}", ""]
    for carpeta, n, expr, fmt, desc in MEDIDAS:
        L.append(f"\t/// {desc}")
        lineas = expr.split("\n")
        if len(lineas) == 1:
            L.append(f"\tmeasure {tmdl_nombre(n)} = {expr}")
        else:
            L.append(f"\tmeasure {tmdl_nombre(n)} =")
            L += [f"\t\t\t{x}" for x in lineas]
        if fmt:
            L.append(f"\t\tformatString: {fmt}")
        L.append(f"\t\tdisplayFolder: {carpeta}")
        L.append(f"\t\tlineageTag: {gid('m', n)}")
        L.append("")
    L += [
        "\tcolumn Oculto",
        "\t\tdataType: int64",
        "\t\tisHidden",
        "\t\tformatString: 0",
        f"\t\tlineageTag: {gid('c', 'Medidas', 'Oculto')}",
        "\t\tsummarizeBy: none",
        "\t\tsourceColumn: Oculto",
        "",
        "\t\tannotation SummarizationSetBy = User",
        "",
        "\tpartition Medidas = m",
        "\t\tmode: import",
        "\t\tsource =",
        "\t\t\t\tlet",
        "\t\t\t\t    Origen = #table(type table [Oculto = Int64.Type], {})",
        "\t\t\t\tin",
        "\t\t\t\t    Origen",
        "",
    ]
    return "\n".join(L)


def escribir_modelo(base: Path, carpeta_datos: str) -> None:
    sm = base / f"{NOMBRE}.SemanticModel"
    d = sm / "definition"
    (d / "tables").mkdir(parents=True, exist_ok=True)
    j(sm / ".platform", {
        "$schema": f"{SCHEMA}/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "SemanticModel", "displayName": NOMBRE},
        "config": {"version": "2.0", "logicalId": gid("semanticmodel")},
    })
    j(sm / "definition.pbism", {
        "$schema": f"{SCHEMA}/item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.2",
        "settings": {},
    })
    txt(d / "database.tmdl", "database\n\tcompatibilityLevel: 1567\n")
    orden = ["CarpetaDatos"] + list(TABLAS) + ["Medidas"]
    model = [
        "model Model",
        "\tculture: en-US",
        "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
                "\tsourceQueryCulture: es-EC",
        "\tdataAccessOptions",
        "\t\tlegacyRedirects",
        "\t\treturnErrorValuesAsNull",
        "",
        f"annotation PBI_QueryOrder = {json.dumps(orden, ensure_ascii=False)}",
        "",
        "annotation __PBI_TimeIntelligenceEnabled = 0",
        "",
    ] + [f"ref table {t}" for t in orden[1:]] + [""]
    txt(d / "model.tmdl", "\n".join(model))
    ruta = carpeta_datos.replace('"', '""')
    txt(d / "expressions.tmdl", "\n".join([
        "/// Carpeta con los CSV del dashboard (powerbi/datos de tu copia del repo). Debe terminar en \\",
        f'expression CarpetaDatos = "{ruta}" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]',
        f"\tlineageTag: {gid('e', 'CarpetaDatos')}",
        "",
        "\tannotation PBI_ResultType = Text",
        "",
    ]))
    rel = []
    for ft, fc, tt, tc in RELACIONES:
        rel += [f"relationship {gid('r', ft, fc, tt)}", f"\tfromColumn: {ft}.{fc}", f"\ttoColumn: {tt}.{tc}", ""]
    txt(d / "relationships.tmdl", "\n".join(rel))
    for n, t in TABLAS.items():
        txt(d / "tables" / f"{n}.tmdl", tmdl_tabla(n, t))
    txt(d / "tables" / "Medidas.tmdl", tmdl_medidas())


# =============================================================================
# Informe (PBIR)
# =============================================================================
VC = f"{SCHEMA}/item/report/definition/visualContainer/2.0.0/schema.json"
PG = f"{SCHEMA}/item/report/definition/page/2.0.0/schema.json"

ENTIDAD_MEDIDAS = "Medidas"


def lit(v) -> dict:
    if isinstance(v, bool):
        s = "true" if v else "false"
    elif isinstance(v, (int, float)):
        s = f"{v}D"
    else:
        s = "'" + str(v).replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": s}}}


def col(entidad: str, prop: str) -> dict:
    return {"Column": {"Expression": {"SourceRef": {"Entity": entidad}}, "Property": prop}}


def med(nombre: str) -> dict:
    return {"Measure": {"Expression": {"SourceRef": {"Entity": ENTIDAD_MEDIDAS}}, "Property": nombre}}


def proj(campo: dict, nombre_visible: str | None = None) -> dict:
    if "Aggregation" in campo:
        c = campo["Aggregation"]["Expression"]["Column"]
        ent, prop = c["Expression"]["SourceRef"]["Entity"], c["Property"]
        p = {"field": campo, "queryRef": f"Avg({ent}.{prop})", "nativeQueryRef": f"Promedio de {prop}"}
        if nombre_visible:
            p["displayName"] = nombre_visible
        return p
    if "Column" in campo:
        ent = campo["Column"]["Expression"]["SourceRef"]["Entity"]
        prop = campo["Column"]["Property"]
    else:
        ent = campo["Measure"]["Expression"]["SourceRef"]["Entity"]
        prop = campo["Measure"]["Property"]
    p = {"field": campo, "queryRef": f"{ent}.{prop}", "nativeQueryRef": prop}
    if nombre_visible:
        p["displayName"] = nombre_visible
    return p


def C(e, p, nombre=None):
    return proj(col(e, p), nombre)


def M(n, nombre=None):
    return proj(med(n), nombre)


# ---------------------------------------------------------------- estilo
# Inspirado en un dashboard limpio: fondo gris verdoso, tarjetas blancas sin borde,
# títulos en negrita, KPIs con etiqueta pequeña en mayúsculas y mini gráficos.
TINTA = "#191919"
GRIS = "#6B746E"
GRIS_CLARO = "#9AA39D"
LINEA = "#E8ECE9"
FONDO = "#EEF1EE"
BLANCO = "#FFFFFF"
VERDE = "#1E9E4A"
VERDE_OSCURO = "#146C34"
ROJO = "#E03E52"
AMBAR = "#E8A317"

# Paleta categórica de productos (validada: CVD y visión normal sobre fondo blanco).
COLOR_PRODUCTO = {
    "Banano": "#1E9E4A",
    "Cacao": "#6A4CE2",
    "Café verde": "#F2A600",
    "Aguacate": "#257DE0",
    "Arroz": "#EE7FAC",
}
# Segmentos ordinales: rampa de un solo tono (verde oscuro -> claro) + gris para "Monitorear".
COLOR_SEGMENTO = {
    "Nicho prioritario": "#146C34",
    "Consolidar": "#2FA65A",
    "Potencial latente": "#9BD3A8",
    "Monitorear": "#D5DBD7",
}


def color(hex_: str) -> dict:
    return {"solid": {"color": lit(hex_)}}


def sel_valor(entidad: str, prop: str, valor: str) -> dict:
    return {"data": [{"scopeId": {"Comparison": {
        "ComparisonKind": 0,
        "Left": col(entidad, prop),
        "Right": {"Literal": {"Value": "'" + valor.replace("'", "''") + "'"}},
    }}}]}


def sel_medida(nombre: str) -> dict:
    return {"metadata": f"{ENTIDAD_MEDIDAS}.{nombre}"}


def colores_por_valor(entidad: str, prop: str, mapa: dict) -> list:
    return [{"properties": {"fill": color(c)}, "selector": sel_valor(entidad, prop, v)} for v, c in mapa.items()]


def colores_producto() -> list:
    return colores_por_valor("DimProducto", "producto", COLOR_PRODUCTO)


def colores_segmento() -> list:
    return colores_por_valor("DimSegmento", "segmento", COLOR_SEGMENTO)


def titulo(texto: str | None, subtitulo: str | None = None) -> dict:
    if texto is None:
        return {"title": [{"properties": {"show": lit(False)}}]}
    o = {"title": [{"properties": {"show": lit(True), "text": lit(texto)}}]}
    if subtitulo:
        o["subTitle"] = [{"properties": {"show": lit(True), "text": lit(subtitulo)}}]
    return o


def etiqueta_kpi(texto: str) -> dict:
    """Título de tarjeta estilo 'FLEET UTILIZATION': pequeño, mayúsculas, gris."""
    return {"title": [{"properties": {
        "show": lit(True), "text": lit(texto.upper()), "fontSize": lit(8), "bold": lit(False),
        "fontColor": color(GRIS), "alignment": lit("left")}}],
        "padding": [{"properties": {"top": lit(4), "bottom": lit(0), "left": lit(4), "right": lit(4)}}]}


def sin_fondo() -> dict:
    return {"background": [{"properties": {"show": lit(False)}}],
            "padding": [{"properties": {"top": lit(0), "bottom": lit(0), "left": lit(0), "right": lit(0)}}]}


EJES_OCULTOS = {
    "categoryAxis": [{"properties": {"show": lit(False)}}],
    "valueAxis": [{"properties": {"show": lit(False), "gridlineShow": lit(False)}}],
    "legend": [{"properties": {"show": lit(False)}}],
}


class Pagina:
    def __init__(self, clave: str, nombre: str, descripcion: str):
        self.clave = clave
        self.id = vid("page", clave)
        self.nombre = nombre
        self.visuales: list[dict] = []
        self._barra_superior(descripcion)

    def add(self, clave, x, y, w, h, visual: dict):
        self.visuales.append({
            "$schema": VC,
            "name": vid("visual", self.clave, clave),
            "position": {"x": x, "y": y, "z": len(self.visuales) * 1000, "width": w, "height": h,
                         "tabOrder": len(self.visuales) * 1000},
            "visual": visual,
        })

    # ---- piezas de diseño
    def panel(self, clave, x, y, w, h):
        """Tarjeta blanca de fondo (un cuadro de texto vacío con fondo blanco)."""
        self.add(clave, x, y, w, h, {
            "visualType": "textbox",
            "objects": {"general": [{"properties": {"paragraphs": [{"textRuns": [{"value": ""}]}]}}]},
            "visualContainerObjects": {
                "background": [{"properties": {"show": lit(True), "color": color(BLANCO), "transparency": lit(0)}}],
                "border": [{"properties": {"show": lit(False)}}],
                "title": [{"properties": {"show": lit(False)}}],
            },
            "drillFilterOtherVisuals": True,
        })

    def texto(self, clave, x, y, w, h, parrafos: list, alineacion: str | None = None):
        pars = []
        for p in parrafos:
            runs = p if isinstance(p, list) else [p]
            par = {"textRuns": [{"value": t, "textStyle": est} for t, est in runs]}
            if alineacion:
                par["horizontalTextAlignment"] = alineacion
            pars.append(par)
        self.add(clave, x, y, w, h, {
            "visualType": "textbox",
            "objects": {"general": [{"properties": {"paragraphs": pars}}]},
            "visualContainerObjects": {"background": [{"properties": {"show": lit(False)}}],
                                       "title": [{"properties": {"show": lit(False)}}]},
            "drillFilterOtherVisuals": True,
        })

    def seccion(self, clave, x, y, w, texto_):
        self.texto(clave, x, y, w, 34, [(texto_, {"fontWeight": "bold", "fontSize": "15pt", "color": TINTA})])

    def _barra_superior(self, descripcion: str):
        self.panel("nav_fondo", 0, 0, 1280, 52)
        self.texto("marca", 16, 8, 330, 38, [[
            ("◼ ", {"fontSize": "14pt", "color": VERDE_OSCURO}),
            ("Agro Ecuador", {"fontWeight": "bold", "fontSize": "13pt", "color": TINTA}),
            ("  ·  Inteligencia de mercados", {"fontSize": "10pt", "color": GRIS}),
        ]])
        self.add("nav", 360, 8, 640, 38, {
            "visualType": "pageNavigator",
            "visualContainerObjects": {"title": [{"properties": {"show": lit(False)}}],
                                       "background": [{"properties": {"show": lit(False)}}]},
            "drillFilterOtherVisuals": True,
        })
        self.texto("fuente", 1010, 14, 254, 30,
                   [("BACI 2017-2024 · INEC ESPAC", {"fontSize": "9pt", "color": GRIS})], alineacion="right")
        self.texto("subtitulo", 16, 54, 1080, 26, [(descripcion, {"fontSize": "9pt", "color": GRIS})])

    # ---- visuales con datos
    def segmentador(self, clave, x, y, w, h, entidad, prop, nombre, grupo=None):
        v = {
            "visualType": "slicer",
            "query": {"queryState": {"Values": {"projections": [C(entidad, prop)]}}},
            "objects": {
                "data": [{"properties": {"mode": lit("Dropdown")}}],
                "header": [{"properties": {"show": lit(True), "text": lit(nombre), "fontColor": color(GRIS),
                                           "textSize": lit(8), "bold": lit(False)}}],
            },
            "visualContainerObjects": {**titulo(None), **sin_fondo()},
            "drillFilterOtherVisuals": True,
        }
        if grupo:
            v["syncGroup"] = {"groupName": grupo, "fieldChanges": True, "filterChanges": True}
        self.add(clave, x, y, w, h, v)

    def tarjeta(self, clave, x, y, w, h, medida, etiqueta, tamano=20):
        self.add(clave, x, y, w, h, {
            "visualType": "card",
            "query": {"queryState": {"Values": {"projections": [M(medida)]}}},
            "objects": {"labels": [{"properties": {"fontSize": lit(tamano), "color": color(TINTA)}}],
                        "categoryLabels": [{"properties": {"show": lit(False)}}]},
            "visualContainerObjects": {**etiqueta_kpi(etiqueta),
                                       "background": [{"properties": {"show": lit(False)}}]},
            "drillFilterOtherVisuals": True,
        })

    def mini(self, clave, x, y, w, h, tipo, medida, color_=VERDE):
        """Mini gráfico sin ejes (estilo sparkline) por año."""
        objetos = {**EJES_OCULTOS, "dataPoint": [{"properties": {"fill": color(color_)}}]}
        if tipo == "areaChart":
            objetos["lineStyles"] = [{"properties": {"strokeWidth": lit(2)}}]
        self.add(clave, x, y, w, h, {
            "visualType": tipo,
            "query": {"queryState": {"Category": {"projections": [C("DimAnio", "anio", "Año")]},
                                     "Y": {"projections": [M(medida)]}}},
            "objects": objetos,
            "visualContainerObjects": {**titulo(None), **sin_fondo()},
            "drillFilterOtherVisuals": True,
        })

    def grafico(self, clave, x, y, w, h, tipo, roles: dict, nombre, subtitulo=None, orden=None, objetos=None,
                contenedor=None):
        q = {"queryState": {r: {"projections": ps} for r, ps in roles.items()}}
        if orden:
            campo, direccion = orden
            q["sortDefinition"] = {"sort": [{"field": campo, "direction": direccion}], "isDefaultSort": True}
        v = {"visualType": tipo, "query": q, "visualContainerObjects": {**titulo(nombre, subtitulo), **(contenedor or {})},
             "drillFilterOtherVisuals": True}
        if objetos:
            v["objects"] = objetos
        self.add(clave, x, y, w, h, v)

    def json(self) -> dict:
        return {"$schema": PG, "name": self.id, "displayName": self.nombre, "displayOption": "FitToPage",
                "height": 720, "width": 1280}


LEYENDA_ARRIBA = [{"properties": {"show": lit(True), "position": lit("TopLeft"), "fontSize": lit(9),
                                  "labelColor": color(GRIS), "showTitle": lit(False)}}]


def construir_paginas() -> list[Pagina]:
    paginas = []
    nichos_tabla = [
        C("FactNichos", "rank_nicho", "#"), C("DimPais", "pais", "País"), C("DimProducto", "producto", "Producto"),
        C("DimSegmento", "segmento", "Segmento"), C("FactNichos", "puntaje_nicho", "Puntaje"),
        C("FactNichos", "prob_ganar_cuota", "Prob."), C("FactNichos", "brecha_potencial_usd", "Brecha USD"),
    ]

    # ------------------------------------------------------------ 1. Resumen
    p = Pagina("resumen", "Resumen",
               "Banano, cacao, café verde, aguacate y arroz · último año con datos: 2024 · nichos = previsión 2025")
    # Bloque KPIs de exportación
    p.panel("pan_exp", 16, 84, 752, 180)
    p.seccion("t_exp", 32, 94, 400, "Exportaciones de Ecuador")
    for i, (medida, etiqueta, mini_tipo, mini_medida) in enumerate([
        ("Exportaciones último año (USD)", "Exportaciones 2024 · USD", "clusteredColumnChart", "Exportaciones Ecuador (USD)"),
        ("Cuota mundial último año", "Cuota de Ecuador en el mundo", "areaChart", "Cuota de Ecuador"),
        ("Mercados atendidos", "Mercados atendidos", "areaChart", "Mercados atendidos"),
    ]):
        x = 32 + i * 244
        p.tarjeta(f"k_exp{i}", x, 130, 228, 62, medida, etiqueta)
        p.mini(f"m_exp{i}", x + 4, 196, 220, 58, mini_tipo, mini_medida)
    # Bloque KPIs de nichos
    p.panel("pan_nic", 784, 84, 480, 180)
    p.seccion("t_nic", 800, 94, 290, "Nichos de mercado 2025")
    p.segmentador("f_prod", 1100, 90, 150, 42, "DimProducto", "producto", "Producto", "producto")
    for i, (medida, etiqueta) in enumerate([
        ("Nichos prioritarios", "Nichos prioritarios"),
        ("Brecha en nichos prioritarios (USD)", "Brecha en nichos · USD"),
        ("Mercados evaluados", "Mercados evaluados"),
    ]):
        p.tarjeta(f"k_nic{i}", 800 + i * 152, 130, 148, 62, medida, etiqueta)
    p.grafico("seg_barra", 796, 196, 460, 62, "hundredPercentStackedBarChart",
              {"Y": [M("Mercados evaluados")], "Series": [C("DimSegmento", "segmento", "Segmento")]},
              None,
              objetos={**EJES_OCULTOS,
                       "legend": [{"properties": {"show": lit(True), "position": lit("Bottom"), "fontSize": lit(8),
                                                  "labelColor": color(GRIS), "showTitle": lit(False)}}],
                       "dataPoint": colores_segmento()},
              contenedor=sin_fondo())
    # Tendencia y ranking
    p.grafico("linea_exp", 16, 280, 752, 228, "lineChart",
              {"Category": [C("DimAnio", "anio", "Año")], "Y": [M("Exportaciones Ecuador (USD)")],
               "Series": [C("DimProducto", "producto", "Producto")]},
              "Exportaciones por año y producto", "USD, BACI",
              objetos={"legend": LEYENDA_ARRIBA, "dataPoint": colores_producto()})
    p.grafico("tabla_nichos", 784, 280, 480, 424, "tableEx", {"Values": nichos_tabla},
              "Ranking de nichos país-producto", "Puntaje = probabilidad de ganar cuota × espacio sin capturar",
              orden=(col("FactNichos", "rank_nicho"), "Ascending"))
    # Abajo: cambio de cuota y mezcla de productos
    p.grafico("cuota", 16, 524, 368, 180, "columnChart",
              {"Category": [C("DimPais", "pais", "País")],
               "Y": [M("Ganancia de cuota (pp)", "Gana cuota"), M("Pérdida de cuota (pp)", "Pierde cuota")]},
              "Cambio de cuota 2024 · 15 mayores destinos", "Puntos porcentuales frente a 2023",
              objetos={"legend": [{"properties": {"show": lit(False)}}],
                       "categoryAxis": [{"properties": {"show": lit(False)}}],
                       "valueAxis": [{"properties": {"show": lit(True), "gridlineShow": lit(False)}}],
                       "dataPoint": [
                           {"properties": {"fill": color(VERDE)}, "selector": sel_medida("Ganancia de cuota (pp)")},
                           {"properties": {"fill": color(ROJO)}, "selector": sel_medida("Pérdida de cuota (pp)")}]})
    p.panel("pan_mix", 400, 524, 368, 180)
    p.texto("t_mix", 412, 530, 344, 28, [("Exportaciones 2024 por producto", {"fontWeight": "bold", "fontSize": "11pt", "color": TINTA})])
    p.grafico("mix_barra", 408, 560, 352, 26, "hundredPercentStackedBarChart",
              {"Y": [M("Exportaciones último año (USD)")], "Series": [C("DimProducto", "producto", "Producto")]},
              None, objetos={**EJES_OCULTOS, "dataPoint": colores_producto()}, contenedor=sin_fondo())
    p.grafico("mix_tabla", 404, 590, 360, 110, "tableEx",
              {"Values": [C("DimProducto", "producto", "Producto"), M("Exportaciones último año (USD)", "USD"),
                          M("Participación en exportaciones", "%")]},
              None, orden=(med("Exportaciones último año (USD)"), "Descending"), contenedor=sin_fondo())
    paginas.append(p)

    # ------------------------------------------------------------ 2. Matriz de nichos
    p = Pagina("matriz", "Matriz de nichos",
               "Derecha: el modelo espera que Ecuador gane cuota en 2025 · Abajo: Ecuador vende poco frente a su potencial gravitacional")
    p.panel("pan_sc", 16, 84, 816, 412)
    p.seccion("t_sc", 32, 94, 420, "Matriz de nichos 2024 → 2025")
    p.segmentador("f_prod", 520, 90, 146, 42, "DimProducto", "producto", "Producto", "producto")
    p.segmentador("f_reg", 674, 90, 146, 42, "DimPais", "region", "Región", "region")
    p.grafico("scatter", 24, 136, 800, 352, "scatterChart",
              {"Category": [C("FactNichos", "mercado", "Mercado")],
               "Series": [C("DimSegmento", "segmento", "Segmento")],
               "X": [M("Probabilidad de ganar cuota")],
               "Y": [M("Realización del potencial", "% del potencial realizado")],
               "Size": [M("Tamaño del mercado 2024 (USD)")]},
              None,
              objetos={"legend": LEYENDA_ARRIBA, "dataPoint": colores_segmento()},
              contenedor=sin_fondo())
    p.panel("pan_k", 848, 84, 416, 412)
    p.seccion("t_k", 864, 94, 380, "Dónde está el dinero")
    p.tarjeta("k_n", 864, 130, 184, 62, "Nichos prioritarios", "Nichos prioritarios")
    p.tarjeta("k_b", 1056, 130, 196, 62, "Brecha en nichos prioritarios (USD)", "Brecha en nichos · USD")
    p.grafico("seg_bar", 856, 200, 400, 288, "clusteredBarChart",
              {"Category": [C("DimSegmento", "segmento", "Segmento")], "Y": [M("Brecha de potencial (USD)")]},
              "Brecha de potencial por segmento", "USD no capturados frente al modelo gravitacional",
              orden=(col("DimSegmento", "segmento"), "Ascending"),
              objetos={"dataPoint": colores_segmento(),
                       "valueAxis": [{"properties": {"show": lit(False), "gridlineShow": lit(False)}}],
                       "labels": [{"properties": {"show": lit(True), "color": color(GRIS), "fontSize": lit(9)}}]},
              contenedor=sin_fondo())
    p.grafico("tabla", 16, 512, 1248, 192, "tableEx",
              {"Values": [
                  C("DimPais", "pais", "País"), C("DimProducto", "producto", "Producto"),
                  C("DimSegmento", "segmento", "Segmento"), C("FactNichos", "puntaje_nicho", "Puntaje"),
                  C("FactNichos", "prob_ganar_cuota", "Prob. ganar cuota"),
                  C("FactNichos", "importaciones_usd", "Importaciones 2024"),
                  C("FactNichos", "cagr_importaciones_5a", "CAGR 5 años"),
                  C("FactNichos", "exportaciones_ecuador_usd", "Exportaciones Ecuador"),
                  C("FactNichos", "cuota_ecuador", "Cuota"),
                  C("FactNichos", "cambio_cuota_1a_pp", "Cambio cuota (pp)"),
                  C("FactNichos", "potencial_gravitacional_usd", "Potencial USD"),
                  C("FactNichos", "brecha_potencial_usd", "Brecha USD"),
                  C("FactNichos", "distancia_km", "Distancia km"),
              ]},
              "Detalle de mercados evaluados", "Importaciones ≥ 1 M USD en 2024",
              orden=(col("FactNichos", "puntaje_nicho"), "Descending"))
    paginas.append(p)

    # ------------------------------------------------------------ 3. Mapa
    p = Pagina("mapa", "Mapa",
               "Burbujas en la capital de cada país · el potencial no incluye aranceles, acuerdos comerciales ni requisitos sanitarios")
    geo = {"Category": [C("DimPais", "pais", "País")],
           "Y": [proj({"Aggregation": {"Expression": col("DimPais", "lat"), "Function": 1}}, "Latitud")],
           "X": [proj({"Aggregation": {"Expression": col("DimPais", "lon"), "Function": 1}}, "Longitud")]}
    p.panel("pan_m1", 16, 84, 616, 620)
    p.seccion("t_m1", 32, 94, 300, "Dónde vende hoy Ecuador")
    p.segmentador("f_prod", 330, 90, 140, 42, "DimProducto", "producto", "Producto", "producto")
    p.segmentador("f_anio", 478, 90, 140, 42, "DimAnio", "anio", "Año")
    p.grafico("mapa_exp", 24, 140, 600, 556, "map", {**geo, "Size": [M("Exportaciones Ecuador (USD)")]},
              None, objetos={"dataPoint": [{"properties": {"fill": color(VERDE)}}]}, contenedor=sin_fondo())
    p.panel("pan_m2", 648, 84, 616, 620)
    p.seccion("t_m2", 664, 94, 420, "Dónde está el dinero sin capturar")
    p.texto("n_m2", 664, 124, 580, 22,
            [("Brecha frente al potencial gravitacional 2024 · USD", {"fontSize": "9pt", "color": GRIS})])
    p.grafico("mapa_brecha", 656, 152, 600, 544, "map", {**geo, "Size": [M("Brecha de potencial (USD)")]},
              None, objetos={"dataPoint": [{"properties": {"fill": color(AMBAR)}}]}, contenedor=sin_fondo())
    paginas.append(p)

    # ------------------------------------------------------------ 4. Tendencias
    p = Pagina("tendencias", "Tendencias",
               "Cómo evolucionan la demanda mundial, la cuota de Ecuador y la producción nacional")
    p.segmentador("f_prod", 1110, 50, 154, 34, "DimProducto", "producto", "Producto", "producto")
    lin = {"legend": LEYENDA_ARRIBA, "dataPoint": colores_producto()}
    p.grafico("dem", 16, 92, 616, 300, "lineChart",
              {"Category": [C("DimAnio", "anio", "Año")], "Y": [M("Importaciones del mercado (USD)", "Importaciones mundiales")],
               "Series": [C("DimProducto", "producto", "Producto")]},
              "Demanda mundial", "Importaciones de todos los países, USD", objetos=lin)
    p.grafico("cuota", 648, 92, 616, 300, "lineChart",
              {"Category": [C("DimAnio", "anio", "Año")], "Y": [M("Cuota de Ecuador")],
               "Series": [C("DimProducto", "producto", "Producto")]},
              "Cuota de Ecuador", "Exportaciones de Ecuador / importaciones mundiales", objetos=lin)
    p.grafico("prod", 16, 408, 616, 296, "clusteredColumnChart",
              {"Category": [C("DimAnio", "anio", "Año")], "Y": [M("Producción (t)")],
               "Series": [C("DimProducto", "producto", "Producto")]},
              "Producción nacional", "Toneladas, INEC ESPAC · banano 2021-2023 solo de exportación", objetos=lin)
    p.grafico("crec", 648, 408, 616, 296, "clusteredBarChart",
              {"Category": [C("DimPais", "pais", "País")],
               "Y": [M("Importaciones top 10 mercados de mayor crecimiento", "CAGR 2019-2024")]},
              "Mercados que más crecen", "Crecimiento anual de importaciones 2019-2024 · mercados ≥ 1 M USD",
              orden=(med("Importaciones top 10 mercados de mayor crecimiento"), "Descending"),
              objetos={"dataPoint": [{"properties": {"fill": color(VERDE)}}],
                       "valueAxis": [{"properties": {"show": lit(False), "gridlineShow": lit(False)}}],
                       "labels": [{"properties": {"show": lit(True), "color": color(GRIS), "fontSize": lit(9)}}]})
    paginas.append(p)

    # ------------------------------------------------------------ 5. Modelo
    p = Pagina("modelo", "Modelo",
               "Backtest 2019-2023: entrenar con años previos y predecir si Ecuador gana > 0,1 pp de cuota al año siguiente")
    p.panel("pan_k", 16, 84, 1248, 120)
    p.seccion("t_k", 32, 94, 600, "¿Cuánto confiar en el modelo?")
    for i, (m, e) in enumerate([
        ("AUC Random Forest", "AUC Random Forest"),
        ("AUC regla ingenua", "AUC regla ingenua (cuota actual)"),
        ("Mejora del modelo vs regla ingenua", "Mejora del modelo"),
    ]):
        p.tarjeta(f"k{i}", 32 + i * 300, 130, 280, 66, m, e, tamano=22)
    p.grafico("auc", 16, 220, 816, 300, "lineChart",
              {"Category": [C("FactBacktest", "anio_prueba", "Año de prueba")], "Y": [M("AUC-ROC")],
               "Series": [C("FactBacktest", "modelo", "Modelo")]},
              "AUC-ROC por año de prueba", "1,0 = ordena perfecto · 0,5 = azar",
              objetos={"legend": LEYENDA_ARRIBA, "dataPoint": colores_por_valor("FactBacktest", "modelo", {
                  "Random Forest": VERDE, "Regresión logística": "#257DE0", "Regla ingenua (cuota actual)": GRIS_CLARO})})
    p.grafico("ap", 848, 220, 416, 300, "clusteredBarChart",
              {"Category": [C("FactBacktest", "modelo", "Modelo")], "Y": [M("Precisión promedio")]},
              "Precisión promedio 2019-2023", "Tasa base ≈ 16 %",
              orden=(med("Precisión promedio"), "Descending"),
              objetos={"dataPoint": colores_por_valor("FactBacktest", "modelo", {
                  "Random Forest": VERDE, "Regresión logística": "#257DE0", "Regla ingenua (cuota actual)": GRIS_CLARO}),
                  "valueAxis": [{"properties": {"show": lit(False), "gridlineShow": lit(False)}}],
                  "labels": [{"properties": {"show": lit(True), "color": color(GRIS), "fontSize": lit(9)}}]})
    p.panel("pan_t", 16, 536, 1248, 168)
    p.texto("lectura", 32, 546, 1216, 150, [
        ("Lectura honesta", {"fontWeight": "bold", "fontSize": "13pt", "color": TINTA}),
        ("• El modelo mejora a la regla ingenua (ordenar por la cuota actual) en unos 3 puntos de AUC: aporta, pero la "
         "mayor parte de la señal es el impulso que Ecuador ya trae en cada mercado.", {"fontSize": "10pt", "color": TINTA}),
        ("• El puntaje de nicho combina esa probabilidad con la brecha gravitacional. Es un criterio para ordenar y "
         "priorizar, no una predicción de ventas. La brecha por sí sola no predice ganancias de cuota a un año.",
         {"fontSize": "10pt", "color": TINTA}),
        ("• Alcance: 5 productos tradicionales. Productos no tradicionales (pitahaya, maracuyá, brócoli, etc.) "
         "requieren extraer sus HS6 de BACI y volver a correr el pipeline.", {"fontSize": "10pt", "color": TINTA}),
    ])
    paginas.append(p)
    return paginas


def escribir_informe(base: Path) -> None:
    rp = base / f"{NOMBRE}.Report"
    d = rp / "definition"
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    j(rp / ".platform", {
        "$schema": f"{SCHEMA}/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "Report", "displayName": NOMBRE},
        "config": {"version": "2.0", "logicalId": gid("report")},
    })
    j(rp / "definition.pbir", {
        "$schema": f"{SCHEMA}/item/report/definitionProperties/2.0.0/schema.json",
        "version": "4.0",
        "datasetReference": {"byPath": {"path": f"../{NOMBRE}.SemanticModel"}},
    })
    j(d / "version.json", {"$schema": f"{SCHEMA}/item/report/definition/versionMetadata/1.0.0/schema.json",
                           "version": "2.0.0"})
    tema_dir = rp / "StaticResources" / "RegisteredResources"
    tema_dir.mkdir(parents=True, exist_ok=True)
    j(tema_dir / TEMA, tema())
    j(d / "report.json", {
        "$schema": f"{SCHEMA}/item/report/definition/report/3.0.0/schema.json",
        "themeCollection": {"customTheme": {
            "name": TEMA, "reportVersionAtImport": {"visual": "2.0.0", "report": "3.0.0", "page": "2.0.0"},
            "type": "RegisteredResources"}},
        "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources",
                              "items": [{"name": TEMA, "path": TEMA, "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "exportDataMode": "AllowSummarized",
                     "defaultDrillFilterOtherVisuals": True, "allowChangeFilterTypes": True,
                     "useEnhancedTooltips": True},
    })
    paginas = construir_paginas()
    j(d / "pages" / "pages.json", {
        "$schema": f"{SCHEMA}/item/report/definition/pagesMetadata/1.0.0/schema.json",
        "pageOrder": [p.id for p in paginas], "activePageName": paginas[0].id,
    })
    for p in paginas:
        j(d / "pages" / p.id / "page.json", p.json())
        for v in p.visuales:
            j(d / "pages" / p.id / "visuals" / v["name"] / "visual.json", v)


def tema() -> dict:
    """Tema del informe. Valida contra reportThemeSchema de Microsoft (powerbi-desktop-samples)."""
    sol = lambda c: {"solid": {"color": c}}  # noqa: E731
    return {
        "name": "Agroexportacion",
        "dataColors": list(COLOR_PRODUCTO.values()) + ["#00B894", "#F47230", "#008A17"],
        "background": BLANCO,
        "foreground": TINTA,
        "tableAccent": VERDE,
        "good": VERDE,
        "neutral": AMBAR,
        "bad": ROJO,
        "maximum": VERDE_OSCURO,
        "center": "#9BD3A8",
        "minimum": "#EEF7F0",
        "textClasses": {
            "callout": {"fontSize": 20, "fontFace": "Segoe UI Semibold", "color": TINTA},
            "title": {"fontSize": 11, "fontFace": "Segoe UI Semibold", "color": TINTA},
            "header": {"fontSize": 10, "fontFace": "Segoe UI Semibold", "color": TINTA},
            "label": {"fontSize": 9, "fontFace": "Segoe UI", "color": GRIS},
        },
        "visualStyles": {
            "page": {"*": {
                "background": [{"color": sol(FONDO), "transparency": 0}],
                "outspace": [{"color": sol(FONDO), "transparency": 0}],
            }},
            "*": {"*": {
                "background": [{"show": True, "color": sol(BLANCO), "transparency": 0}],
                "border": [{"show": False}],
                "dropShadow": [{"show": False}],
                "padding": [{"top": 12, "bottom": 10, "left": 14, "right": 14}],
                "title": [{"show": True, "fontSize": 12, "bold": True, "fontColor": sol(TINTA), "alignment": "left"}],
                "subTitle": [{"fontSize": 9, "fontColor": sol(GRIS)}],
                "visualHeader": [{"show": True, "transparency": 0}],
                "categoryAxis": [{"labelColor": sol(GRIS), "fontSize": 9, "showAxisTitle": False,
                                  "gridlineShow": False}],
                "valueAxis": [{"labelColor": sol(GRIS), "fontSize": 9, "showAxisTitle": False,
                               "gridlineColor": sol(LINEA), "gridlineStyle": "solid"}],
                "legend": [{"labelColor": sol(GRIS), "fontSize": 9, "showTitle": False}],
            }},
            "lineChart": {"*": {
                "lineStyles": [{"strokeWidth": 2, "showMarker": False}],
            }},
            "tableEx": {"*": {
                "grid": [{"gridVertical": False, "gridHorizontal": True, "gridHorizontalColor": sol(LINEA),
                          "rowPadding": 6, "outlineColor": sol(BLANCO)}],
                "columnHeaders": [{"bold": True, "fontColor": sol(TINTA), "backColor": sol(BLANCO), "fontSize": 9,
                                   "outlineColor": sol(LINEA), "outlineStyle": 2}],
                "values": [{"fontColorPrimary": sol(TINTA), "fontColorSecondary": sol(TINTA),
                            "backColorPrimary": sol(BLANCO), "backColorSecondary": sol(BLANCO), "fontSize": 9}],
            }},
            "pageNavigator": {"*": {
                "fill": [{"$id": "default", "show": False}, {"$id": "hover", "show": True, "fillColor": sol(FONDO)},
                         {"$id": "selected", "show": False}],
                "outline": [{"$id": "default", "show": False}, {"$id": "selected", "show": False}],
                "text": [{"$id": "default", "fontColor": sol(GRIS), "fontSize": 10, "bold": False},
                         {"$id": "selected", "fontColor": sol(TINTA), "fontSize": 10, "bold": True,
                          "underline": True}],
                "background": [{"show": False}],
            }},
            "textbox": {"*": {
                "background": [{"show": False}],
                "padding": [{"top": 0, "bottom": 0, "left": 0, "right": 0}],
                "visualHeader": [{"show": False}],
            }},
            "slicer": {"*": {
                "background": [{"show": False}],
                "padding": [{"top": 0, "bottom": 0, "left": 0, "right": 0}],
                "items": [{"fontColor": sol(TINTA), "textSize": 9}],
            }},
            "card": {"*": {
                "background": [{"show": False}],
                "visualHeader": [{"show": False}],
            }},
        },
    }


def j(ruta: Path, obj) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def txt(ruta: Path, s: str) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(s, encoding="utf-8", newline="\n")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ruta-generica", action="store_true",
                    help="Usa una ruta de ejemplo en lugar de la carpeta real (para el repo).")
    ap.add_argument("--carpeta-datos", help="Ruta absoluta a powerbi/datos (por defecto, la de este repo).")
    a = ap.parse_args()
    if a.ruta_generica:
        carpeta = RUTA_GENERICA
    else:
        carpeta = str(Path(a.carpeta_datos).resolve() if a.carpeta_datos else DATOS.resolve())
        sep = "\\" if "\\" in carpeta else "/"
        carpeta = carpeta.rstrip("\\/") + sep
    SALIDA.mkdir(parents=True, exist_ok=True)
    j(SALIDA / f"{NOMBRE}.pbip", {
        "$schema": f"{SCHEMA}/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0",
        "artifacts": [{"report": {"path": f"{NOMBRE}.Report"}}],
        "settings": {"enableAutoRecovery": True},
    })
    escribir_modelo(SALIDA, carpeta)
    escribir_informe(SALIDA)
    print(f"Proyecto generado en {SALIDA}")
    print(f"CarpetaDatos = {carpeta}")


if __name__ == "__main__":
    main()
