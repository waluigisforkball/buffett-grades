"""Buffett Grade scoring engine.
Usage: python3 score.py inputs.json judgment.json out.json
Quant (70 pts) + judgment (30 pts) -> letter grade. Valuation is separate.
"""
import json, sys, statistics as st

def cagr(new, old, yrs):
    if not old or not new or old <= 0 or new <= 0 or yrs <= 0: return None
    return (new / old) ** (1 / yrs) - 1

def tier(v, steps):
    for thr, pts in steps:
        if v >= thr: return pts
    return 0

def dcf(oe, g, r, tg=0.025, years=10):
    v, cf = 0, oe
    for t in range(1, years + 1):
        cf *= 1 + g
        v += cf / (1 + r) ** t
    return v + cf * (1 + tg) / (r - tg) / (1 + r) ** years

def letter(f):
    return "A" if f >= .85 else "B" if f >= .7 else "C" if f >= .55 else "D" if f >= .4 else "F"

def principles(pr, pc, pm, pd, ps, j, val, c, ret, label, dfcf, sh_g, pos_frac, n_yrs, om_sd):
    """Letter grade + one plain-English line per Buffett principle."""
    out = []
    f = pr / 25 * .6 + (j["moat"] - 1) / 4 * .4
    out.append(["Moat", letter(f), f"Earns {ret:.0f}% on capital ({label.split(' ')[0]}) and rates {j['moat']}/5 on competitive advantage."])
    f = (pc + pm) / 25
    out.append(["Consistency", letter(f), f"Profitable {round(pos_frac*n_yrs)} of {n_yrs} years; margins swing about {om_sd:.0f} points year to year."])
    f = pd / 15
    why = ("Holds more cash than debt." if c.get("net_cash") else
           "Cash flow is negative or too small to pay down debt." if dfcf is None else
           f"Could pay off all debt with {dfcf:.1f} years of free cash flow.")
    out.append(["Financial strength", letter(f), why])
    f = (j["mgmt"] - 1) / 4 * .4 + (j["capital"] - 1) / 4 * .4 + ps / 5 * .2
    sh = "" if sh_g is None else (f" Share count {'shrinking' if sh_g < -0.005 else 'growing' if sh_g > 0.01 else 'flat'} ({sh_g*100:+.1f}%/yr).")
    out.append(["Management", letter(f), f"Management {j['mgmt']}/5, capital allocation {j['capital']}/5.{sh}"])
    mos = val.get("mos")
    if mos is None:
        out.append(["Price", "F", "No positive owner earnings, so there's no value to compare the price against."])
    else:
        g = "A" if mos >= .25 else "B" if mos >= .10 else "C" if mos >= 0 else "D" if mos >= -.30 else "F"
        out.append(["Price", g, f"Price is {abs(mos)*100:.0f}% {'below' if mos >= 0 else 'above'} the base-case value estimate."])
    inn = c["circle"] == "in"
    out.append(["Circle of competence", "In" if inn else "Out",
                (f"In your circle ({c['core']}, your strongest area)." if c.get("core") else "In your circle.") if inn else "Outside your circle: lean harder on the numbers here."])
    return out

def score(t, c, j):
    R = c["ratios"]; F = c["fin"]
    cur = R[0]; hist = R[1:]
    price, mcap = cur[6], cur[5]
    shares_now = mcap / price                       # millions
    fx = c.get("fx_to_usd", 1.0)
    notes = []

    # 1. Returns on capital (25)
    if c.get("financial"):
        vals = [r[2] for r in hist if r[2] is not None]; label = "ROE (financial co.)"
        ret = st.mean(vals); pts_ret = tier(ret, [(25, 25), (20, 22), (15, 18), (10, 11), (5, 5)])
    else:
        vals = [r[1] for r in hist if r[1] is not None]; label = "ROIC"
        if not vals:
            vals = [r[2] * 0.6 for r in hist if r[2] is not None]; label = "ROE×0.6 (no ROIC)"
        ret = st.mean(vals); pts_ret = tier(ret, [(25, 25), (20, 22), (15, 18), (10, 11), (5, 5)])
    if any(v < 0 for v in vals): pts_ret = max(0, pts_ret - 5); notes.append("negative return year")

    # 2. Earnings consistency (15)
    ni = [f[3] for f in F if f[3] is not None]
    pos_frac = sum(1 for v in ni if v > 0) / len(ni)
    eps = [f[4] for f in F if f[4] is not None]
    eps_g = cagr(eps[0], eps[-1], len(eps) - 1)
    pts_cons = round(8 * pos_frac) + (tier(eps_g, [(0.10, 7), (0.05, 5), (0.0, 3)]) if eps_g is not None else 0)

    # 3. Margins (10): level 5 + stability 5
    om = [f[2] for f in F if f[2] is not None]
    om_avg, om_sd = st.mean(om), st.pstdev(om)
    pts_marg = tier(om_avg, [(25, 5), (15, 4), (8, 2)]) + tier(-om_sd, [(-2, 5), (-4, 3), (-8, 1)])

    # 4. Debt (15): debt / free cash flow
    dfcf = cur[4]
    if c.get("net_cash"): dfcf = 0.0; notes.append("net cash: more cash than debt")
    pts_debt = 0 if dfcf is None else tier(-dfcf, [(-1, 15), (-2, 13), (-3, 10), (-5, 6), (-8, 3)])
    if dfcf is None: notes.append("FCF negative or n/a: debt can't be covered from cash flow")

    # 5. Share count (5): implied diluted shares = net income / EPS
    sh = [(f[3] / f[4]) for f in F if f[3] and f[4] and f[3] / f[4] > 0]
    sh_g = cagr(sh[0], sh[-1], len(sh) - 1) if len(sh) >= 2 else None
    pts_sh = 0 if sh_g is None else tier(-sh_g, [(0.01, 5), (-0.005, 3), (-0.02, 1)])

    quant = pts_ret + pts_cons + pts_marg + pts_debt + pts_sh
    judg = (j["moat"] + j["mgmt"] + j["capital"]) / 15 * 30
    total = round(quant + judg)
    grade = "A" if total >= 85 else "B" if total >= 72 else "C" if total >= 60 else "D" if total >= 45 else "F"

    # Valuation: owner earnings ~ avg FCF of last 3 FY / current shares
    fcf3 = [f[5] for f in F[:3] if f[5] is not None]
    ni3 = [f[3] for f in F[:3] if f[3] is not None]
    # Owner earnings: financials use net income (their cash flow is distorted by lending);
    # others blend avg FCF and avg net income so heavy growth capex isn't over-penalized.
    base_oe = st.mean(ni3) if c.get("financial") else (st.mean(fcf3) + st.mean(ni3)) / 2
    oe = base_oe * fx / shares_now
    rev_g = cagr(F[0][1], F[-1][1], len(F) - 1) or 0
    g_base = max(0.0, min(0.12, min(rev_g, eps_g) if eps_g is not None else rev_g))
    val = None
    if oe > 0:
        base = dcf(oe, g_base, 0.09); low = dcf(oe, g_base / 2, 0.10)
        mos = (base - price) / base
        verdict = "Undervalued" if mos >= 0.25 else "Fair" if mos >= 0 else "Expensive"
        val = {"owner_earnings_ps": round(oe, 2), "growth_used": round(g_base, 3),
               "iv_low": round(low, 2), "iv_base": round(base, 2), "mos": round(mos, 3), "verdict": verdict}
    else:
        val = {"owner_earnings_ps": round(oe, 2), "verdict": "N/A — no positive owner earnings"}

    return {
        "ticker": t, "name": c["name"], "group": c["group"], "circle": c["circle"], "core": c.get("core"),
        "price": price, "price_date": cur[0], "market_cap_b": round(mcap / 1000, 1), "shares_m": round(shares_now),
        "pe": round(mcap / (F[0][3] * fx), 1) if F[0][3] and F[0][3] > 0 else None,
        "principles": principles(pts_ret, pts_cons, pts_marg, pts_debt, pts_sh, j, val, c, ret, label, dfcf, sh_g, pos_frac, len(ni), om_sd),
        "score": total, "grade": grade, "quant": quant, "judgment": round(judg, 1),
        "parts": {"returns": [pts_ret, 25, f"{label} avg {ret:.1f}%"],
                  "consistency": [pts_cons, 15, f"profitable {sum(1 for v in ni if v>0)}/{len(ni)} yrs; EPS growth {'' if eps_g is None else f'{eps_g*100:.1f}%/yr'}"],
                  "margins": [pts_marg, 10, f"op margin avg {om_avg:.1f}%, swing ±{om_sd:.1f}pp"],
                  "debt": [pts_debt, 15, "debt/FCF n/a" if dfcf is None else f"debt = {dfcf:.1f}× annual FCF"],
                  "shares": [pts_sh, 5, "n/a" if sh_g is None else f"share count {sh_g*100:+.1f}%/yr"]},
        "judg": j, "valuation": val, "notes": notes,
        "history": {"years": [f[0] for f in F][::-1], "revenue": [f[1] for f in F][::-1],
                    "eps": [f[4] for f in F][::-1], "net_income": [f[3] for f in F][::-1], "fcf": [f[5] for f in F][::-1], "op_margin": [f[2] for f in F][::-1]},
        "fx": fx,
        "currency_note": f"Financials reported in {c['currency']}, converted to USD at about {fx}" if c.get("currency") else None,
    }

if __name__ == "__main__":
    inp = json.load(open(sys.argv[1])); jud = json.load(open(sys.argv[2]))
    rows = [score(t, c, jud[t]) for t, c in inp["companies"].items()]
    rows.sort(key=lambda r: -r["score"])
    json.dump({"as_of": inp["as_of"], "source": inp["source"], "companies": rows}, open(sys.argv[3], "w"), indent=1)
    for r in rows:
        v = r["valuation"]
        print(f'{r["ticker"]:6} {r["grade"]} {r["score"]:3}  q{r["quant"]:2} j{r["judgment"]:4}  ${r["price"]:>8}  IV {v.get("iv_base","—"):>8}  {v["verdict"]}')
