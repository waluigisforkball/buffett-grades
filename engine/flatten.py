import json,sys
d=json.load(open(sys.argv[1])); src=d["source"]
rows=[];hist=[]
for r in d["companies"]:
    v=r["valuation"];p=r["parts"];j=r["judg"]
    rows.append({"ticker":r["ticker"],"name":r["name"],"group":r["group"],
      "circle":"In circle" if r["circle"]=="in" else "Outside circle","core":r["core"] or "",
      "grade":r["grade"],"score":r["score"],"quant":r["quant"],"judgment":r["judgment"],
      "price":r["price"],"price_date":r["price_date"],"market_cap_b":r["market_cap_b"],"shares_m":r["shares_m"],"pe":r["pe"],
      "owner_earnings_ps":v["owner_earnings_ps"],"growth_used":v.get("growth_used"),
      "iv_low":v.get("iv_low"),"iv_base":v.get("iv_base"),"mos":v.get("mos"),"verdict":v["verdict"].split(" —")[0],
      **{f"pts_{k}":p[k][0] for k in p},**{f"why_{k}":p[k][2] for k in p},
      "moat":j["moat"],"mgmt":j["mgmt"],"capital":j["capital"],"note":j["note"],
      "principles":json.dumps(r["principles"]),"flags":"; ".join(r["notes"]+([r["currency_note"]] if r["currency_note"] else []))})
    h=r["history"]; fx=r.get("fx",1.0)
    cv=lambda v: None if v is None else round(v*fx,1)
    for i,y in enumerate(h["years"]):
        hist.append({"ticker":r["ticker"],"year":y,"revenue_m":cv(h["revenue"][i]),"net_income_m":cv(h["net_income"][i]),"fcf_m":cv(h["fcf"][i]),"eps":h["eps"][i],"op_margin":h["op_margin"][i]})
code=open("score.py").read()
meta=[{"label":"score.py","value":code,"type":"code","lang":"python"},{"label":"Input","value":f"inputs.json + judgment.json, figures from {src}, as of {d['as_of']}"}]
json.dump({"rows":rows,"meta":meta},open("grades.json","w"))
json.dump({"rows":hist,"meta":[{"label":"Input","value":f"Annual financials from {src}, as of {d['as_of']}"}]},open("history.json","w"))
print(len(rows),len(hist))
