import json, urllib.parse, urllib.request
from app import search
def raw(**p):
    q = urllib.parse.urlencode({"draw": 1, "start": 0, "length": 3, **p})
    r = urllib.request.Request("https://greenbook.nafdac.gov.ng/?" + q, headers={"X-Requested-With": "XMLHttpRequest", "Accept": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=30))
rows = search("paracetamol"); r = rows[0]
out = [f"n={len(rows)}", json.dumps({k: r.get(k) for k in ("NAFDAC", "product_name", "status")})]
n = r["NAFDAC"]
out.append(f"by search[value]={len(search(n))}")
for extra in ({"search_nrn": n}, {"search_nafdac": n}, {"columns[0][data]": "NAFDAC", "columns[0][search][value]": n, "columns[0][searchable]": "true"}, {"search[value]": n, "columns[0][data]": "NAFDAC", "columns[0][name]": "NAFDAC", "columns[0][searchable]": "true"}):
    d = raw(**extra); out.append(f"{list(extra)[-1]} -> {d.get('recordsFiltered')} {[x.get('NAFDAC') for x in d['data']]}")
print("::error::" + "%0A".join(out))
