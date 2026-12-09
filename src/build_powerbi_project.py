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


def titulo(texto: str, subtitulo: str | None = None) -> dict:
    o = {"title": [{"properties": {"show": lit(True), "text": lit(texto)}}]}
    if subtitulo:
        o["subTitle"] = [{"properties": {"show": lit(True), "text": lit(subtitulo)}}]
    return o


class Pagina:
    def __init__(self, clave: str, nombre: str):
        self.clave = clave
        self.id = vid("page", clave)
        self.nombre = nombre
        self.visuales: list[dict] = []

    def add(self, clave, x, y, w, h, visual: dict):
        self.visuales.append({
            "$schema": VC,
            "name": vid("visual", self.clave, clave),
            "position": {"x": x, "y": y, "z": len(self.visuales) * 1000, "width": w, "height": h,
                         "tabOrder": len(self.visuales) * 1000},
            "visual": visual,
        })

    # ---- tipos de visual
    def texto(self, clave, x, y, w, h, parrafos: list[tuple[str, dict]]):
        pars = [{"textRuns": [{"value": t, "textStyle": est}]} for t, est in parrafos]
        self.add(clave, x, y, w, h, {
            "visualType": "textbox",
            "objects": {"general": [{"properties": {"paragraphs": pars}}]},
            "drillFilterOtherVisuals": True,
        })

    def encabezado(self, titulo_txt: str, bajada: str):
        self.texto("encabezado", 24, 12, 900, 70, [
            (titulo_txt, {"fontWeight": "bold", "fontSize": "20pt", "color": "#1F3B2C"}),
            (bajada, {"fontSize": "10pt", "color": "#5A6B60"}),
        ])

    def segmentador(self, clave, x, y, w, h, entidad, prop, nombre, grupo=None):
        v = {
            "visualType": "slicer",
            "query": {"queryState": {"Values": {"projections": [C(entidad, prop)]}}},
            "objects": {"data": [{"properties": {"mode": lit("Dropdown")}}]},
            "visualContainerObjects": titulo(nombre),
            "drillFilterOtherVisuals": True,
        }
        if grupo:
            v["syncGroup"] = {"groupName": grupo, "fieldChanges": True, "filterChanges": True}
        self.add(clave, x, y, w, h, v)

    def tarjeta(self, clave, x, y, w, h, medida, nombre):
        self.add(clave, x, y, w, h, {
            "visualType": "card",
            "query": {"queryState": {"Values": {"projections": [M(medida)]}}},
            "objects": {"labels": [{"properties": {"fontSize": lit(24)}}],
                        "categoryLabels": [{"properties": {"show": lit(False)}}]},
            "visualContainerObjects": titulo(nombre),
            "drillFilterOtherVisuals": True,
        })

    def grafico(self, clave, x, y, w, h, tipo, roles: dict, nombre, subtitulo=None, orden=None, objetos=None):
        q = {"queryState": {r: {"projections": ps} for r, ps in roles.items()}}
        if orden:
            campo, direccion = orden
            q["sortDefinition"] = {"sort": [{"field": campo, "direction": direccion}], "isDefaultSort": True}
        v = {"visualType": tipo, "query": q, "visualContainerObjects": titulo(nombre, subtitulo),
             "drillFilterOtherVisuals": True}
        if objetos:
            v["objects"] = objetos
        self.add(clave, x, y, w, h, v)

    def json(self) -> dict:
        return {"$schema": PG, "name": self.id, "displayName": self.nombre, "displayOption": "FitToPage",
                "height": 720, "width": 1280}


def construir_paginas() -> list[Pagina]:
    paginas = []

    # ------------------------------------------------------------ 1. Resumen
    p = Pagina("resumen", "1. Resumen ejecutivo")
    p.encabezado("¿Dónde puede crecer la agroexportación de Ecuador?",
                 "Banano, cacao, café verde, aguacate y arroz · comercio BACI 2017-2024 · modelo de ganancia de cuota para 2025")
    p.segmentador("f_prod", 960, 12, 300, 64, "DimProducto", "producto", "Producto", "producto")
    for i, (m, n) in enumerate([
        ("Exportaciones último año (USD)", "Exportaciones 2024 (USD)"),
        ("Variación anual exportaciones", "Variación vs 2023"),
        ("Cuota mundial último año", "Cuota de Ecuador en el mundo"),
        ("Mercados atendidos", "Mercados atendidos"),
        ("Nichos prioritarios", "Nichos prioritarios"),
    ]):
        p.tarjeta(f"kpi{i}", 24 + i * 248, 92, 236, 100, m, n)
    p.grafico("linea_exp", 24, 206, 600, 240, "lineChart",
              {"Category": [C("DimAnio", "anio", "Año")], "Y": [M("Exportaciones Ecuador (USD)")],
               "Series": [C("DimProducto", "producto", "Producto")]},
              "Exportaciones de Ecuador por año (USD)")
    p.grafico("top_dest", 640, 206, 616, 240, "clusteredBarChart",
              {"Category": [C("DimPais", "pais", "País")], "Y": [M("Exportaciones top 10 destinos", "Exportaciones (USD)")]},
              "Top 10 destinos de Ecuador (todo el periodo filtrado)",
              orden=(med("Exportaciones top 10 destinos"), "Descending"))
    p.grafico("tabla_nichos", 24, 460, 1232, 244, "tableEx",
              {"Values": [
                  C("FactNichos", "rank_nicho", "#"), C("DimPais", "pais", "País"), C("DimProducto", "producto", "Producto"),
                  C("DimSegmento", "segmento", "Segmento"), C("FactNichos", "puntaje_nicho", "Puntaje"),
                  C("FactNichos", "prob_ganar_cuota", "Prob. ganar cuota 2025"),
                  C("FactNichos", "cuota_ecuador", "Cuota actual"),
                  C("FactNichos", "ratio_realizacion", "% del potencial"),
                  C("FactNichos", "brecha_potencial_usd", "Brecha (USD)"),
                  C("FactNichos", "importaciones_usd", "Tamaño mercado (USD)"),
              ]},
              "Ranking de nichos país-producto", "Ordenado por puntaje = probabilidad de ganar cuota x espacio sin capturar",
              orden=(col("FactNichos", "rank_nicho"), "Ascending"))
    paginas.append(p)

    # ------------------------------------------------------------ 2. Matriz de nichos
    p = Pagina("matriz", "2. Matriz de nichos")
    p.encabezado("Matriz de nichos 2024 → 2025",
                 "Derecha = el modelo espera que Ecuador gane cuota · Abajo = Ecuador vende poco frente a su potencial gravitacional")
    p.segmentador("f_prod", 820, 12, 210, 64, "DimProducto", "producto", "Producto", "producto")
    p.segmentador("f_reg", 1046, 12, 210, 64, "DimPais", "region", "Región", "region")
    p.grafico("scatter", 24, 92, 760, 400, "scatterChart",
              {"Category": [C("FactNichos", "mercado", "Mercado")],
               "Series": [C("DimSegmento", "segmento", "Segmento")],
               "X": [M("Probabilidad de ganar cuota")],
               "Y": [M("Realización del potencial", "% del potencial realizado")],
               "Size": [M("Tamaño del mercado 2024 (USD)")]},
              "Probabilidad de ganar cuota vs % del potencial ya realizado",
              "Tamaño de la burbuja = importaciones del mercado")
    p.tarjeta("k_n", 800, 92, 220, 96, "Nichos prioritarios", "Nichos prioritarios")
    p.tarjeta("k_b", 1036, 92, 220, 96, "Brecha en nichos prioritarios (USD)", "Brecha en nichos prioritarios (USD)")
    p.grafico("seg_bar", 800, 200, 456, 292, "clusteredBarChart",
              {"Category": [C("DimSegmento", "segmento", "Segmento")], "Y": [M("Brecha de potencial (USD)")]},
              "Brecha de potencial por segmento (USD)",
              orden=(col("DimSegmento", "segmento"), "Ascending"))
    p.grafico("tabla", 24, 506, 1232, 200, "tableEx",
              {"Values": [
                  C("DimPais", "pais", "País"), C("DimProducto", "producto", "Producto"),
                  C("DimSegmento", "segmento", "Segmento"), C("FactNichos", "puntaje_nicho", "Puntaje"),
                  C("FactNichos", "prob_ganar_cuota", "Prob. ganar cuota"),
                  C("FactNichos", "importaciones_usd", "Importaciones 2024"),
                  C("FactNichos", "cagr_importaciones_5a", "CAGR 5 años"),
                  C("FactNichos", "exportaciones_ecuador_usd", "Exportaciones Ecuador"),
                  C("FactNichos", "cuota_ecuador", "Cuota"),
                  C("FactNichos", "cambio_cuota_1a_pp", "Cambio cuota (pp)"),
                  C("FactNichos", "potencial_gravitacional_usd", "Potencial (USD)"),
                  C("FactNichos", "brecha_potencial_usd", "Brecha (USD)"),
                  C("FactNichos", "distancia_km", "Distancia (km)"),
              ]},
              "Detalle de mercados evaluados (importaciones ≥ 1 M USD)",
              orden=(col("FactNichos", "puntaje_nicho"), "Descending"))
    paginas.append(p)

    # ------------------------------------------------------------ 3. Mapa
    p = Pagina("mapa", "3. Mapa de destinos")
    p.encabezado("Dónde vende hoy Ecuador y dónde está el dinero sin capturar",
                 "Burbujas ubicadas en la capital de cada país")
    p.segmentador("f_prod", 820, 12, 210, 64, "DimProducto", "producto", "Producto", "producto")
    p.segmentador("f_anio", 1046, 12, 210, 64, "DimAnio", "anio", "Año (mapa izquierdo)")
    geo = {"Category": [C("DimPais", "pais", "País")],
           "Y": [proj({"Aggregation": {"Expression": col("DimPais", "lat"), "Function": 1}}, "Latitud")],
           "X": [proj({"Aggregation": {"Expression": col("DimPais", "lon"), "Function": 1}}, "Longitud")]}
    p.grafico("mapa_exp", 24, 92, 610, 520, "map", {**geo, "Size": [M("Exportaciones Ecuador (USD)")]},
              "Exportaciones de Ecuador (USD)", "Responde al año y al producto")
    p.grafico("mapa_brecha", 646, 92, 610, 520, "map", {**geo, "Size": [M("Brecha de potencial (USD)")]},
              "Brecha frente al potencial gravitacional 2024 (USD)", "Responde al producto; siempre 2024")
    p.texto("nota", 24, 624, 1232, 80, [
        ("Cómo leerlo: una burbuja grande a la izquierda es un mercado ya ganado; una burbuja grande a la derecha es "
         "demanda que Ecuador podría captar según su tamaño, distancia, frontera e idioma (modelo gravitacional PPML). "
         "El potencial no incluye aranceles, acuerdos comerciales ni requisitos sanitarios.", {"fontSize": "10pt", "color": "#5A6B60"}),
    ])
    paginas.append(p)

    # ------------------------------------------------------------ 4. Tendencias
    p = Pagina("tendencias", "4. Tendencias")
    p.encabezado("Tendencias de demanda, cuota y producción",
                 "La demanda mundial crece distinto por producto; la cuota de Ecuador muestra dónde gana o pierde terreno")
    p.segmentador("f_prod", 1046, 12, 210, 64, "DimProducto", "producto", "Producto", "producto")
    p.grafico("dem", 24, 92, 610, 300, "lineChart",
              {"Category": [C("DimAnio", "anio", "Año")], "Y": [M("Importaciones del mercado (USD)", "Importaciones mundiales (USD)")],
               "Series": [C("DimProducto", "producto", "Producto")]},
              "Importaciones mundiales por producto (USD)")
    p.grafico("cuota", 646, 92, 610, 300, "lineChart",
              {"Category": [C("DimAnio", "anio", "Año")], "Y": [M("Cuota de Ecuador")],
               "Series": [C("DimProducto", "producto", "Producto")]},
              "Cuota de Ecuador en las importaciones mundiales")
    p.grafico("prod", 24, 404, 610, 300, "clusteredColumnChart",
              {"Category": [C("DimAnio", "anio", "Año")], "Y": [M("Producción (t)")],
               "Series": [C("DimProducto", "producto", "Producto")]},
              "Producción nacional (t, INEC ESPAC)", "Banano: 2021-2023 solo banano de exportación; desde 2024 incluye otros")
    p.grafico("crec", 646, 404, 610, 300, "clusteredBarChart",
              {"Category": [C("DimPais", "pais", "País")],
               "Y": [M("Importaciones top 10 mercados de mayor crecimiento", "CAGR importaciones 2019-2024")]},
              "Top 10 mercados con mayor crecimiento de importaciones (2019-2024)",
              "Mercados ≥ 1 M USD en 2024",
              orden=(med("Importaciones top 10 mercados de mayor crecimiento"), "Descending"))
    paginas.append(p)

    # ------------------------------------------------------------ 5. Modelo
    p = Pagina("modelo", "5. Confiabilidad del modelo")
    p.encabezado("¿Cuánto confiar en el modelo?",
                 "Backtest 2019-2023: entrenar con años previos y predecir si Ecuador gana > 0,1 pp de cuota al año siguiente")
    p.tarjeta("k_rf", 24, 92, 300, 100, "AUC Random Forest", "AUC Random Forest")
    p.tarjeta("k_nv", 340, 92, 300, 100, "AUC regla ingenua", "AUC regla ingenua (cuota actual)")
    p.tarjeta("k_dl", 656, 92, 300, 100, "Mejora del modelo vs regla ingenua", "Mejora del modelo (AUC)")
    p.grafico("auc", 24, 206, 760, 340, "lineChart",
              {"Category": [C("FactBacktest", "anio_prueba", "Año de prueba")], "Y": [M("AUC-ROC")],
               "Series": [C("FactBacktest", "modelo", "Modelo")]},
              "AUC-ROC por año de prueba", "1,0 = ordena perfecto · 0,5 = azar")
    p.grafico("ap", 800, 206, 456, 340, "clusteredBarChart",
              {"Category": [C("FactBacktest", "modelo", "Modelo")], "Y": [M("Precisión promedio")]},
              "Precisión promedio (promedio 2019-2023)", "Tasa base ≈ 16 %",
              orden=(med("Precisión promedio"), "Descending"))
    p.texto("lectura", 24, 560, 1232, 144, [
        ("Lectura honesta", {"fontWeight": "bold", "fontSize": "12pt", "color": "#1F3B2C"}),
        ("• El modelo mejora a la regla ingenua (ordenar por la cuota actual) en unos 3 puntos de AUC: aporta, pero la "
         "mayor parte de la señal es el impulso que Ecuador ya trae en cada mercado.", {"fontSize": "10pt"}),
        ("• El puntaje de nicho combina esa probabilidad con la brecha gravitacional. Es un criterio para ordenar y "
         "priorizar, no una predicción de ventas. La brecha por sí sola no predice ganancias de cuota a un año.", {"fontSize": "10pt"}),
        ("• Alcance: 5 productos tradicionales. Productos no tradicionales (pitahaya, maracuyá, brócoli, etc.) "
         "requieren extraer sus HS6 de BACI y volver a correr el pipeline.", {"fontSize": "10pt"}),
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
    # Paleta categórica validada (orden fijo): azul, naranja, aqua, amarillo, magenta, verde, violeta, rojo.
    return {
        "name": "Agroexportacion",
        "dataColors": ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"],
        "background": "#FFFFFF",
        "foreground": "#191919",
        "tableAccent": "#1F3B2C",
        "good": "#008a17",
        "neutral": "#f2a600",
        "bad": "#ec4647",
        "maximum": "#1F3B2C",
        "center": "#8FB59A",
        "minimum": "#EEF4EF",
        "textClasses": {
            "callout": {"fontSize": 24, "fontFace": "Segoe UI Semibold", "color": "#1F3B2C"},
            "title": {"fontSize": 12, "fontFace": "Segoe UI Semibold", "color": "#191919"},
            "header": {"fontSize": 11, "fontFace": "Segoe UI Semibold", "color": "#191919"},
            "label": {"fontSize": 10, "fontFace": "Segoe UI", "color": "#666666"},
        },
        "visualStyles": {
            "page": {"*": {"background": [{"color": {"solid": {"color": "#F6F8F6"}}, "transparency": 0}]}},
            "*": {"*": {
                "background": [{"show": True, "color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
                "border": [{"show": True, "color": {"solid": {"color": "#E3E8E4"}}, "radius": 6}],
                "padding": [{"top": 8, "bottom": 8, "left": 10, "right": 10}],
            }},
            "textbox": {"*": {
                "background": [{"show": False}],
                "border": [{"show": False}],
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
