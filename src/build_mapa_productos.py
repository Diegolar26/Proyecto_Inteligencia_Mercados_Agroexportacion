"""Genera mapa/mapa_productos_ecuador.html: un HTML autocontenido (sin internet)
con dos mapas por producto:

1. Ecuador por provincia: producción (t) según INEC ESPAC 2025 (tabulados T12-T48).
2. Mundo: destinos de las exportaciones de Ecuador (USD). Fuente por cultivo:
   - BCE por subpartida NANDINA de 10 dígitos (`data/raw/bce/`), si hay datos
     para las subpartidas del cultivo en `correspondencia_espac_nandina.csv`;
   - si no, BACI por HS6 (solo los códigos propios del cultivo, no canastas);
   - si no hay código propio, el mapa mundial dice "sin código propio".

Todo es dirigido por datos:
- Cualquier cultivo que aparezca en los tabulados provinciales de ESPAC entra
  solo al selector (no hay lista fija).
- `data/templates/mapa_catalogo_productos.csv` da el nombre a mostrar y la nota.
- `data/templates/correspondencia_espac_hs6.csv` vincula cada cultivo con sus
  códigos HS6 (fresco y procesados) y el factor a equivalente primario.
  Un HS6 entra al mapa mundial cuando aparece en los flujos BACI (ver
  `python src/baci_ingest.py --hs6-desde-correspondencia ...`).

Uso:  python src/build_mapa_productos.py
"""
from __future__ import annotations

import json
import math
import re
import unicodedata
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
ESPAC_2025 = ROOT / "data/raw/fuentes_2025_2026/inec_espac_2025/tabulados_csv"
INEC_2021_2024 = ROOT / "data/processed/inec_supply_t2_t6.csv"
# Flujos BACI: se prefiere el extracto amplio (todos los HS6 de la correspondencia,
# solo exportaciones de Ecuador); si no existe, se usa el de 5 productos del modelo.
BACI_AMPLIO = ROOT / "data/raw/baci_flujos_ecuador_correspondencia.csv"
BACI = ROOT / "data/raw/baci_filtered_flows.csv"
CATALOGO = ROOT / "data/templates/mapa_catalogo_productos.csv"
CORRESPONDENCIA = ROOT / "data/templates/correspondencia_espac_hs6.csv"
CORRESPONDENCIA_NANDINA = ROOT / "data/templates/correspondencia_espac_nandina.csv"
BCE_DIR = ROOT / "data/raw/bce"  # exportaciones BCE por subpartida y país (csv o xlsx)
GEO_ECU = ROOT / "data/geo/ecuador_provincias_geoboundaries_adm1.geojson"
GEO_MUNDO = ROOT / "data/geo/mundo_naturalearth_110m.geojson"
PLANTILLA = ROOT / "mapa/plantilla_mapa.html"
SALIDA = ROOT / "mapa/mapa_productos_ecuador.html"

# Países que no salen como polígono en Natural Earth 110m: se dibujan como punto.
PUNTOS_EXTRA = {
    "SGP": ("Singapur", 103.8, 1.35), "HKG": ("Hong Kong", 114.2, 22.3),
    "MLT": ("Malta", 14.4, 35.9), "BHR": ("Baréin", 50.55, 26.07),
    "MAC": ("Macao", 113.55, 22.2), "MDV": ("Maldivas", 73.5, 3.2),
    "CUW": ("Curazao", -68.99, 12.17), "SXM": ("Sint Maarten", -63.05, 18.04),
    "MUS": ("Mauricio", 57.55, -20.3), "PYF": ("Polinesia Francesa", -149.4, -17.6),
    "AND": ("Andorra", 1.55, 42.5), "ABW": ("Aruba", -69.97, 12.5),
    "BRB": ("Barbados", -59.55, 13.15), "LCA": ("Santa Lucía", -60.97, 13.9),
    "ATG": ("Antigua y Barbuda", -61.8, 17.1), "GRD": ("Granada", -61.68, 12.1),
    "KNA": ("San Cristóbal y Nieves", -62.75, 17.3), "VCT": ("San Vicente", -61.2, 13.25),
    "DMA": ("Dominica", -61.35, 15.4), "SYC": ("Seychelles", 55.45, -4.6),
    "MCO": ("Mónaco", 7.42, 43.74), "LUX": ("Luxemburgo", 6.13, 49.8),
}
ALIAS_ISO = {"S19": "TWN"}  # BACI "Other Asia, nes" = Taiwán


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", s).strip().upper()


def num(x) -> float | None:
    x = str(x).strip()
    if not x or x.lower() == "nan":
        return None
    try:
        return float(x.replace(".", "").replace(",", "."))
    except ValueError:
        return None


def leer_tabla(path: Path) -> list[list[str]]:
    txt = path.read_text(encoding="latin-1")
    return [line.split(";") for line in txt.splitlines()]


# ---------------------------------------------------------------- ESPAC 2025
def nacional_2025() -> dict[str, dict]:
    """Producción nacional 2025 por cultivo (Solo + Asociado) desde T2 y T6."""
    out: dict[str, dict] = {}
    for t, tipo in (("T2.csv", "Permanente"), ("T6.csv", "Transitorio")):
        actual = None
        for row in leer_tabla(ESPAC_2025 / t)[2:]:
            if row[0].strip():
                actual = row[0].strip()
            if not actual or actual.startswith(("TOTAL", "FUENTE", "OTROS", "La ")):
                continue
            if len(row) < 2 or row[1].strip() not in ("Solo", "Asociado"):
                continue
            prod = num(row[-2])
            d = out.setdefault(actual, {"produccion_tm": 0.0, "tipo": tipo})
            d["produccion_tm"] += prod or 0.0
    return out


def provincial_2025(nac: dict[str, dict]) -> dict[str, dict]:
    """Lee T12..T48 y reconoce el cultivo de cada tabla comparando su total
    nacional de producción con T2/T6 (las tablas no traen el nombre)."""
    res: dict[str, dict] = {}
    for i in range(12, 49):
        rows = leer_tabla(ESPAC_2025 / f"T{i}.csv")
        tot = next((r for r in rows if r[0].strip() == "TOTAL NACIONAL"), None)
        if tot is None:
            continue
        prod_nac = num(tot[4])
        if not prod_nac:
            continue
        cand = [k for k, v in nac.items() if abs(v["produccion_tm"] - prod_nac) <= 2]
        if len(cand) != 1:
            print(f"  aviso: T{i} (prod {prod_nac:,.0f} t) no se pudo asignar: {cand}")
            continue
        cultivo = cand[0]
        prov: dict[str, dict] = {}
        actual = None
        for r in rows:
            name = r[0].strip()
            if name and not name.startswith(("REGIÓN", "TOTAL", "FUENTE", "ZONA")):
                actual = norm(name)
            elif name:
                actual = None
            if actual is None or len(r) < 6 or r[1].strip() not in ("Solo", "Asociado"):
                continue
            d = prov.setdefault(actual, {"sup_cosechada_ha": 0.0, "produccion_tm": 0.0, "ventas_tm": 0.0})
            d["sup_cosechada_ha"] += num(r[3]) or 0.0
            d["produccion_tm"] += num(r[4]) or 0.0
            d["ventas_tm"] += num(r[5]) or 0.0
        prov = {k: v for k, v in prov.items() if v["produccion_tm"] > 0 or v["sup_cosechada_ha"] > 0}
        res[cultivo] = {"tabla": f"T{i}", "provincias": prov, "nacional_tm": prod_nac}
    return res


def serie_nacional(cat: pd.DataFrame) -> dict[str, dict[int, float]]:
    alias = {}
    for _, r in cat.iterrows():
        for a in str(r.get("alias_espac") or "").split("|"):
            if a.strip() and a.strip().lower() != "nan":
                alias[a.strip()] = r["espac_nombre"]
    d = pd.read_csv(INEC_2021_2024)
    d["producto"] = d["producto"].map(lambda p: alias.get(p, p))
    g = d.groupby(["producto", "year"])["produccion_tm"].sum(min_count=1)
    out: dict[str, dict[int, float]] = {}
    for (p, y), v in g.items():
        if pd.notna(v) and v > 0:
            out.setdefault(p, {})[int(y)] = float(v)
    return out


# ---------------------------------------------------------------- Comercio
# Nombres de país del BCE (español, mayúsculas) que no coinciden con Natural Earth.
ALIAS_PAIS = {
    "ESTADOS UNIDOS": "USA", "ESTADOS UNIDOS DE AMERICA": "USA", "PAISES BAJOS": "NLD",
    "PAISES BAJOS (HOLANDA)": "NLD", "HOLANDA": "NLD", "RUSIA": "RUS", "FEDERACION DE RUSIA": "RUS",
    "REINO UNIDO": "GBR", "COREA DEL SUR": "KOR", "COREA (SUR), REPUBLICA DE": "KOR",
    "COREA, REPUBLICA DE": "KOR", "CHINA": "CHN", "CHINA, REPUBLICA POPULAR": "CHN",
    "REPUBLICA CHECA": "CZE", "CHEQUIA": "CZE", "EMIRATOS ARABES UNIDOS": "ARE",
    "TAIWAN": "TWN", "TAIWAN (FORMOSA)": "TWN", "HONG KONG": "HKG", "SINGAPUR": "SGP",
    "REPUBLICA DOMINICANA": "DOM", "BOLIVIA": "BOL", "VENEZUELA": "VEN", "IRAN": "IRN",
    "SIRIA": "SYR", "VIETNAM": "VNM", "VIET NAM": "VNM", "TURQUIA": "TUR", "TURKIYE": "TUR",
    "ARABIA SAUDITA": "SAU", "ARABIA SAUDI": "SAU", "NUEVA ZELANDA": "NZL", "SUDAFRICA": "ZAF",
    "PUERTO RICO": "PRI", "CURAZAO": "CUW", "ARUBA": "ABW", "MALTA": "MLT",
}


def mapa_nombres_pais() -> dict[str, str]:
    gj = json.loads(GEO_MUNDO.read_text(encoding="utf-8"))
    out = {}
    for f in gj["features"]:
        pr = f["properties"]
        for k in ("NAME_ES", "NAME", "NAME_LONG", "FORMAL_ES", "ADMIN"):
            if pr.get(k):
                out[norm(pr[k])] = pr["ADM0_A3"]
    for iso, (nombre, _, _) in PUNTOS_EXTRA.items():
        out[norm(nombre)] = iso
    out.update({norm(k): v for k, v in ALIAS_PAIS.items()})
    return out


def _col(df: pd.DataFrame, *cands: str):
    cols = {norm(c).lower().replace(" ", "_"): c for c in df.columns}
    for c in cands:
        if c in cols:
            return cols[c]
    for c in cands:  # coincidencia parcial
        for k, orig in cols.items():
            if c in k:
                return orig
    return None


def exportaciones_bce() -> pd.DataFrame:
    """Lee los archivos del BCE en data/raw/bce/ y los deja como
    year, codigo (10 dígitos), importer_iso3, value_usd, quantity_tonnes."""
    vacio = pd.DataFrame(columns=["year", "codigo", "importer_iso3", "value_usd", "quantity_tonnes"])
    if not BCE_DIR.exists():
        return vacio
    frames = []
    for f in sorted(BCE_DIR.iterdir()):
        if f.suffix.lower() == ".csv":
            d = pd.read_csv(f, dtype=str, sep=None, engine="python", encoding_errors="replace")
        elif f.suffix.lower() in (".xlsx", ".xls"):
            d = pd.read_excel(f, dtype=str)
        else:
            continue
        cy = _col(d, "anio", "ano", "year", "periodo", "fecha")
        cc = _col(d, "subpartida", "cod_subpartida", "codigo_subpartida", "nandina", "codigo")
        cp = _col(d, "pais_destino", "pais_de_destino", "pais", "destino")
        cv = _col(d, "fob_usd", "valor_fob", "fob")
        cq = _col(d, "toneladas", "tm", "peso_neto", "peso", "kilos", "kg")
        if not all([cy, cc, cp, cv]):
            print(f"  aviso: {f.name} no tiene columnas reconocibles (año, subpartida, país, FOB): {list(d.columns)}")
            continue

        def numero(x: pd.Series) -> pd.Series:
            x = x.astype(str).str.strip()
            # 1.234.567,89 -> 1234567.89 ; 1,234,567.89 -> 1234567.89
            x = x.where(~x.str.contains(r",\d{1,2}$"), x.str.replace(".", "", regex=False).str.replace(",", ".", regex=False))
            return pd.to_numeric(x.str.replace(",", "", regex=False), errors="coerce")

        out = pd.DataFrame({
            "year": pd.to_numeric(d[cy].astype(str).str.extract(r"((?:19|20)\d\d)")[0], errors="coerce"),
            "codigo": d[cc].astype(str).str.replace(r"\D", "", regex=True).str.zfill(10),
            "pais": d[cp].astype(str),
            "value_usd": numero(d[cv]) * (1000 if "miles" in norm(cv).lower() else 1),
        })
        if cq:
            qn = norm(cq).lower()
            out["quantity_tonnes"] = numero(d[cq]) / (1000 if ("kg" in qn or "kilo" in qn) else 1)
        frames.append(out.dropna(subset=["year", "value_usd"]))
        print(f"BCE: {f.name} ({len(out)} filas)")
    if not frames:
        return vacio
    b = pd.concat(frames, ignore_index=True)
    nombres = mapa_nombres_pais()
    b["importer_iso3"] = b["pais"].map(lambda n: nombres.get(norm(n), "?" + str(n).strip().title()))
    sin = sorted(b.loc[b["importer_iso3"].str.startswith("?"), "pais"].unique())
    if sin:
        print(f"  aviso: países BCE sin código ISO3 (se listan en la tabla pero no en el mapa): {sin[:15]}")
    b["year"] = b["year"].astype(int)
    return b


def agregar(g_all: pd.DataFrame, codigo_col: str, valor_col: str, mult: float, fac: dict) -> dict:
    anios = {}
    for y, g in g_all.groupby("year"):
        dest = g.groupby("importer_iso3")[valor_col].sum() * mult
        por = g.groupby(codigo_col)[valor_col].sum() * mult
        a = {"total_usd": round(float(dest.sum())),
             "dest": {k: round(v) for k, v in dest.items() if v >= 1},
             "por_hs": {k: round(v) for k, v in por.items() if v >= 1}}
        if "quantity_tonnes" in g.columns and g["quantity_tonnes"].notna().any():
            q = g.groupby(codigo_col)["quantity_tonnes"].sum(min_count=1).dropna()
            a["ton_por_hs"] = {k: round(float(v)) for k, v in q.items()}
            a["eq_primario_t"] = round(float(sum(v * fac[k] for k, v in q.items() if fac.get(k))))
        anios[str(int(y))] = a
    return anios


def exportaciones() -> pd.DataFrame:
    path = BACI_AMPLIO if BACI_AMPLIO.exists() else BACI
    print(f"Comercio: {path.relative_to(ROOT)}")
    b = pd.read_csv(path, dtype={"hs6": str})
    b = b[b["exporter_iso3"] == "ECU"].copy()
    b["importer_iso3"] = b["importer_iso3"].replace(ALIAS_ISO)
    b["hs6"] = b["hs6"].str.zfill(6)
    return b


# ---------------------------------------------------------------- Geometría
def _rings(geom):
    if geom["type"] == "Polygon":
        return geom["coordinates"]
    if geom["type"] == "MultiPolygon":
        return [ring for poly in geom["coordinates"] for ring in poly]
    return []


def _path(rings, proj, min_d=0.6):
    parts = []
    for ring in rings:
        pts, last = [], None
        for lon, lat in ring:
            x, y = proj(lon, lat)
            if last is None or abs(x - last[0]) + abs(y - last[1]) >= min_d:
                pts.append((x, y))
                last = (x, y)
        if len(pts) >= 3:
            parts.append("M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + "Z")
    return "".join(parts)


def geo_ecuador():
    gj = json.loads(GEO_ECU.read_text(encoding="utf-8"))
    W = 600.0
    # caja continental aprox: lon -81.1..-75.1, lat -5.1..1.5 ; Galápagos se desplaza +6.3° lon
    lon0, lon1, lat0, lat1 = -86.6, -75.1, -5.1, 1.7
    k = W / (lon1 - lon0)

    def proj(lon, lat, shift=0.0):
        return ((lon + shift - lon0) * k, (lat1 - lat) * k)

    out = {}
    for f in gj["features"]:
        name = f["properties"]["shapeName"]
        key = norm(name)
        shift = 6.3 if key == "GALAPAGOS" else 0.0
        out[key] = {"nombre": name.replace("Manabi", "Manabí").replace("Sucumbios", "Sucumbíos"),
                    "d": _path(_rings(f["geometry"]), lambda a, b: proj(a, b, shift), 0.5)}
    gx0, gy0 = proj(-92.2, 1.9, 6.3)
    gx1, gy1 = proj(-88.9, -1.6, 6.3)
    return {"w": W, "h": round((lat1 - lat0) * k, 1), "prov": out,
            "galapagos_box": [round(gx0, 1), round(gy0, 1), round(gx1 - gx0, 1), round(gy1 - gy0, 1)]}


def equal_earth(lon, lat):
    A1, A2, A3, A4 = 1.340264, -0.081106, 0.000893, 0.003796
    M = math.sqrt(3) / 2
    lam, phi = math.radians(lon), math.radians(lat)
    t = math.asin(M * math.sin(phi))
    t2, t6 = t * t, t ** 6
    x = lam * math.cos(t) / (M * (A1 + 3 * A2 * t2 + t6 * (7 * A3 + 9 * A4 * t2)))
    y = t * (A1 + A2 * t2 + t6 * (A3 + A4 * t2))
    return x, y


def geo_mundo():
    gj = json.loads(GEO_MUNDO.read_text(encoding="utf-8"))
    W = 960.0
    xmax, _ = equal_earth(180, 0)
    _, ymax = equal_earth(0, 90)
    k = W / (2 * xmax)

    def proj(lon, lat):
        x, y = equal_earth(lon, lat)
        return (x + xmax) * k, (ymax - y) * k

    _, ybot = proj(0, -58)
    out = {}
    for f in gj["features"]:
        p = f["properties"]
        iso = p["ADM0_A3"]
        if iso == "ATA":
            continue
        out[iso] = {"nombre": p.get("NAME_ES") or p["NAME"], "d": _path(_rings(f["geometry"]), proj, 0.7)}
    puntos = {}
    for iso, (nombre, lon, lat) in PUNTOS_EXTRA.items():
        if iso not in out:
            x, y = proj(lon, lat)
            puntos[iso] = {"nombre": nombre, "x": round(x, 1), "y": round(y, 1)}
    _, ytop = proj(0, 84)
    return {"w": W, "y0": round(ytop, 1), "h": round(ybot - ytop, 1), "paises": out, "puntos": puntos}


# ---------------------------------------------------------------- Ensamblar
def titulo(espac: str) -> str:
    base = espac.split("(")[0].strip().capitalize()
    return base.replace("Cafe", "Café")


def main():
    cat = pd.read_csv(CATALOGO, dtype=str).fillna("")
    cat_by = {r["espac_nombre"]: r for _, r in cat.iterrows()}
    nac25 = nacional_2025()
    prov25 = provincial_2025(nac25)
    serie = serie_nacional(cat)
    exp = exportaciones()
    hs_en_datos = set(exp["hs6"])
    corr = pd.read_csv(CORRESPONDENCIA, dtype=str).fillna("")
    corr_n = pd.read_csv(CORRESPONDENCIA_NANDINA, dtype=str).fillna("")
    bce = exportaciones_bce()
    sp_en_datos = set(bce["codigo"])
    print(f"ESPAC 2025: {len(prov25)} cultivos con tabla provincial")

    productos = []
    for espac, info in prov25.items():
        c = cat_by.get(espac)
        s = dict(serie.get(espac, {}))
        s[2025] = nac25[espac]["produccion_tm"]
        prod = {
            "id": (c["producto_id"] if c is not None else norm(espac).lower().split(" (")[0].replace(" ", "_")),
            "nombre": (c["nombre_mapa"] if c is not None else titulo(espac)),
            "espac": espac,
            "tipo": nac25[espac]["tipo"],
            "tabla": info["tabla"],
            "prov": {k: {kk: round(vv, 1) for kk, vv in v.items()} for k, v in info["provincias"].items()},
            "serie": {str(y): round(v) for y, v in sorted(s.items())},
            "nota": c["nota"] if c is not None else "",
            "hs": [],
            "export": None,
        }
        filas = corr[corr["espac_nombre"] == espac]
        usar = []
        for _, r in filas.iterrows():
            prod["hs"].append({
                "hs6": r["hs6"], "desc": r["hs6_descripcion"], "forma": r["forma"],
                "factor": float(r["factor_eq_primario"]) if r["factor_eq_primario"] else None,
                "fuente": r["fuente_factor"], "confianza": r["confianza"],
                "suma": r["sumar_en_mapa"] == "si", "nota": r["nota"],
                "en_datos": r["hs6"] in hs_en_datos,
            })
            if r["sumar_en_mapa"] == "si":
                usar.append(r["hs6"])
        for _, r in corr_n[corr_n["espac_nombre"] == espac].iterrows():
            prod["hs"].append({
                "hs6": r["subpartida"], "desc": r["descripcion"], "forma": r["forma"],
                "factor": float(r["factor_eq_primario"]) if r["factor_eq_primario"] else None,
                "fuente": r["fuente"], "confianza": {"si": "verificado", "parcial": "parcial"}.get(r["verificado"], "por verificar"),
                "suma": True, "nota": r["nota"], "en_datos": r["subpartida"] in sp_en_datos,
                "nandina": True,
            })
        fac = {h["hs6"]: h["factor"] for h in prod["hs"]}
        sp = [h["hs6"] for h in prod["hs"] if h.get("nandina")]
        eb = bce[bce["codigo"].isin(sp)]
        e = exp[exp["hs6"].isin(usar)]
        if len(eb):
            prod["export"] = agregar(eb, "codigo", "value_usd", 1, fac)
            prod["fuente_export"] = "BCE (subpartida NANDINA, 10 dígitos)"
        elif len(e):
            prod["export"] = agregar(e, "hs6", "value_thousand_usd", 1000, fac)
            prod["fuente_export"] = "BACI (HS6)"
        prod["sin_codigo_propio"] = not usar and not sp
        productos.append(prod)

    con_exp = [p for p in productos if p["export"]]
    sin_exp = [p for p in productos if not p["export"]]
    con_exp.sort(key=lambda p: -max(a["total_usd"] for a in p["export"].values()))
    sin_exp.sort(key=lambda p: p["nombre"])
    data = {
        "generado": pd.Timestamp.now().strftime("%Y-%m-%d"),
        "ecuador": geo_ecuador(),
        "mundo": geo_mundo(),
        "productos": con_exp + sin_exp,
    }
    html = PLANTILLA.read_text(encoding="utf-8").replace(
        "/*__DATA__*/null", json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    SALIDA.write_text(html, encoding="utf-8")
    print(f"OK {SALIDA.relative_to(ROOT)} ({SALIDA.stat().st_size/1024:,.0f} KB); "
          f"{len(con_exp)} productos con exportaciones, {len(sin_exp)} solo producción")
    for p in con_exp:
        a = p["export"].get("2024", {})
        print(f"  {p['nombre']:<18} 2024 USD {a.get('total_usd',0)/1e6:8.1f} M  HS con datos: {sorted(a.get('por_hs',{}))}")


if __name__ == "__main__":
    main()
