"""Descarga importaciones mensuales de los 27 paises de la UE desde Eurostat Comext (DS-045409).

Uso:  python scripts/descargar_eurostat_comext.py data/raw/fuentes_2025_2026/eurostat/eurostat_comext_monthly_2023_2026.csv

Para cada uno de los 5 HS6 del proyecto baja, desde 2023-01 hasta el ultimo mes publicado,
las importaciones desde Ecuador (partner=EC) y desde el mundo (partner=WORLD), en euros y en 100 kg.
Fuente abierta, sin registro. Licencia: reutilizacion libre citando a Eurostat.
"""
import json, sys, urllib.request, itertools, csv, time
EU=["AT","BE","BG","CY","CZ","DE","DK","EE","ES","FI","FR","GR","HR","HU","IE","IT","LT","LU","LV","MT","NL","PL","PT","RO","SE","SI","SK"]
HS=["080390","080440","180100","090111","100610"]
BASE="https://ec.europa.eu/eurostat/api/comext/dissemination/statistics/1.0/data/DS-045409"
out=sys.argv[1]
rows=[]
for hs in HS:
    for partner in ["EC","WORLD"]:
        q="&".join([f"freq=M"]+[f"reporter={r}" for r in EU]+[f"partner={partner}",f"product={hs}","flow=1","indicators=VALUE_IN_EUROS","indicators=QUANTITY_IN_100KG","sinceTimePeriod=2023-01","format=JSON"])
        for a in range(3):
            try:
                d=json.load(urllib.request.urlopen(BASE+"?"+q,timeout=170)); break
            except Exception as e:
                print("retry",hs,partner,e,file=sys.stderr); time.sleep(5)
        ids=d["id"]; size=d["size"]
        cats=[sorted(d["dimension"][k]["category"]["index"].items(),key=lambda x:x[1]) for k in ids]
        for k,v in d["value"].items():
            k=int(k); idx=[]
            for s in reversed(size): idx.append(k%s); k//=s
            idx=idx[::-1]
            rec={ids[i]:cats[i][idx[i]][0] for i in range(len(ids))}
            rec["value"]=v; rows.append(rec)
        print(hs,partner,len(d["value"]),d.get("updated"),file=sys.stderr)
# pivot indicators
from collections import defaultdict
p=defaultdict(dict)
for r in rows:
    key=(r["reporter"],r["partner"],r["product"],r["time"])
    p[key][r["indicators"]]=r["value"]
with open(out,"w",newline="") as f:
    w=csv.writer(f); w.writerow(["reporter_eu2","partner","hs6","period","year","month","value_eur","quantity_100kg"])
    for (rep,par,hs,t),v in sorted(p.items()):
        w.writerow([rep,par,hs,t,t[:4],t[5:7],v.get("VALUE_IN_EUROS",""),v.get("QUANTITY_IN_100KG","")])
print(len(p),"rows",file=sys.stderr)
