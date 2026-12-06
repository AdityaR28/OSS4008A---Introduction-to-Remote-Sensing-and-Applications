"""Rule-based railway chatbot (no API key, no cost). Answers come straight from the project tables."""
import re
from pathlib import Path
import pandas as pd

DATA = Path(__file__).parent / "data"
facts = pd.read_csv(DATA / "railway_table.csv")
subs = pd.read_csv(DATA / "subdivision_priority.csv")
for _df in (facts, subs):
    _df["operator"] = _df["operator"].astype(str).str.replace("\ufffd", "-", regex=False)

PROVINCES = {'AB': 'Alberta', 'BC': 'British Columbia', 'MB': 'Manitoba', 'NB': 'New Brunswick',
             'NL': 'Newfoundland and Labrador', 'NT': 'Northwest Territories', 'NS': 'Nova Scotia',
             'ON': 'Ontario', 'QC': 'Quebec', 'SK': 'Saskatchewan', 'YT': 'Yukon'}
BREAKS = (27.1, 35.3, 45.9)  # length-weighted Moderate / High / Critical (default weights)


def level(p):
    return 'Critical' if p >= BREAKS[2] else 'High' if p >= BREAKS[1] else 'Moderate' if p >= BREAKS[0] else 'Low'


def network_length(group_by, province=None, operator=None, use_type=None, status=None, top_n=10):
    df = facts
    if province: df = df[df.province == province.upper()]
    if operator: df = df[df.operator.str.contains(operator, case=False, na=False, regex=False)]
    if use_type: df = df[df.use_type.str.contains(use_type, case=False, na=False, regex=False)]
    if status:   df = df[df.status.str.contains(status, case=False, na=False, regex=False)]
    out = df.groupby(group_by).length_km.sum().sort_values(ascending=False).head(top_n).round(1)
    return {'total_km': round(float(df.length_km.sum()), 1), 'breakdown': out.to_dict()}


def priority_ranking(province=None, operator=None, min_km=25, top_n=10):
    df = subs[subs.length_km >= min_km]
    if province: df = df[df.province == province.upper()]
    if operator: df = df[df.operator.str.contains(operator, case=False, na=False, regex=False)]
    df = df.sort_values('priority', ascending=False).head(top_n)
    return [{'province': r.province, 'subdivision': r.subdivision, 'operator': r.operator,
             'length_km': r.length_km, 'priority_score': round(r.priority, 1),
             'level': level(r.priority)} for r in df.itertuples()]


METHOD_TEXT = (
    "**How the maintenance priority score works**\n\n"
    "It is a *screening index*, not an inspection result. Score = weighted environmental hazard × exposure, scaled 0–100.\n\n"
    "- Flood/surface-water proximity (JRC GSW), default weight 0.30\n- Slope (ALOS AW3D30), 0.20\n"
    "- Summer vegetation NDVI (MODIS), 0.20\n- Freeze-thaw days (ERA5-Land, 2024), 0.15\n"
    "- Wildfire within 5 km, 2020–2025 (MODIS), 0.15\n\n"
    "Exposure: Freight+Passenger/Passenger 1.0, Freight 0.8, Freight+Tourist 0.7, Unknown 0.6, Tourist 0.5. "
    "Only operational track is scored.\n\n**Limits:** no real track-condition data was used, so results are not validated "
    "against inspections; Yukon is poorly covered (about 25 km scored). Rankings are stable under alternative weights "
    "(Spearman 0.78–0.97; 14 of the top 20 subdivisions always stay).\n\n"
    f"Levels: Moderate ≥ {BREAKS[0]}, High ≥ {BREAKS[1]}, Critical ≥ {BREAKS[2]}."
)

OPERATORS = sorted(facts.operator.dropna().unique(), key=len, reverse=True)
OP_ALIAS = {r'\bcn\b': 'Canadian National', r'\bcp\b': 'Canadian Pacific', r'\bvia\b': 'VIA Rail',
            r'\bgo transit\b': 'GO Transit', r'\bmetrolinx\b': 'GO Transit'}
NUMS = {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10}


def find_province(q):
    ql = q.lower()
    for code, name in PROVINCES.items():
        if name.lower() in ql: return code
    if 'newfoundland' in ql or 'labrador' in ql: return 'NL'
    if 'quebec' in ql or 'québec' in ql: return 'QC'
    m = re.search(r'\b(AB|BC|MB|NB|NL|NT|NS|ON|QC|SK|YT)\b', q)
    if m: return m.group(1)
    m = re.search(r'\b(bc|nb|nl|nt|ns|qc|sk|yt|mb)\b', ql)
    return m.group(1).upper() if m else None


def find_operator(q):
    ql = q.lower()
    for pat, name in OP_ALIAS.items():
        if re.search(pat, ql): return name
    for op in OPERATORS:
        if op.lower() in ql and op.lower() != 'unknown': return op
    return None


def find_top_n(q, default=5):
    m = re.search(r'\b(\d+)\b', q)
    if m: return min(int(m.group(1)), 20)
    for w, n in NUMS.items():
        if re.search(rf'\b{w}\b', q.lower()): return n
    return default


def fmt(n): return f"{n:,.0f}"


def free_answer(q):
    ql = q.lower()
    prov, op, topn = find_province(q), find_operator(q), find_top_n(q)

    if any(w in ql for w in ['nunavut', 'prince edward', ' pei']):
        return "There is no railway data for Nunavut or Prince Edward Island in this dataset (NRCan NRWN)."
    if any(w in ql for w in ['derail', 'delay', 'accident', 'incident', 'safety record', 'ticket', 'price', 'schedule']):
        return ("That is outside this project's data. It covers railway **location, status, use and operator**, "
                "plus the satellite-based maintenance screening map.")

    if any(w in ql for w in ['reliab', 'method', 'calculat', 'accura', 'how is the', 'how was', 'weights',
                             'limitation', 'validated', 'trust', 'how does the']):
        return METHOD_TEXT

    if any(w in ql for w in ['priority', 'maintenance', 'risk', 'worst', 'highest', 'critical', 'hazard']):
        rows = priority_ranking(prov, op, top_n=topn)
        if not rows: return "No subdivisions matched that filter."
        title = (f"Top {len(rows)} subdivisions by maintenance priority"
                 + (f" in {PROVINCES[prov]}" if prov else "") + (f" ({op})" if op else ""))
        lines = [f"**{title}**\n", "| Province | Subdivision | Operator | km | Score | Level |", "|---|---|---|---|---|---|"]
        lines += [f"| {r['province']} | {r['subdivision']} | {r['operator']} | {r['length_km']:.0f} | "
                  f"{r['priority_score']} | {r['level']} |" for r in rows]
        lines.append("\n*Screening estimate from satellite and climate proxies, not an inspection result.*")
        return "\n".join(lines)

    use = next((u for u in ['passenger', 'freight', 'tourist'] if u in ql), None)
    status = ('Operational' if 'operational' in ql or 'active' in ql else
              'Discontinued' if 'discontinued' in ql or 'abandon' in ql else
              'Under Construction' if 'construction' in ql else None)
    if any(w in ql for w in ['how much', 'how many km', 'length', 'km', 'kilomet', 'track', 'which provinces',
                             'by province', 'operate', 'operator', 'who runs', 'miles']):
        if any(w in ql for w in ['by use', 'use type', 'by status']):
            gb = 'status' if 'status' in ql else 'use_type'
        elif prov:
            gb = 'operator'
        else:
            gb = 'province'
        if op and not prov: gb = 'province'
        res = network_length(gb, prov, op, use, status, top_n=topn if topn != 5 else 10)
        who = ((PROVINCES[prov] if prov else 'Canada') + (f" – {op}" if op else "")
               + (f" – {use} track" if use else "") + (f" – {status}" if status else ""))
        lines = [f"**{who}: {fmt(res['total_km'])} km**\n",
                 "| " + gb.replace('_', ' ').title() + " | km |", "|---|---|"]
        lines += [f"| {k} | {fmt(v)} |" for k, v in res['breakdown'].items()]
        if not status:
            oper = network_length('status', prov, op, use, 'Operational')['total_km']
            lines.append(f"\nOf this, **{fmt(oper)} km** is operational "
                         "(the rest is discontinued, under construction or unknown).")
        if use == 'passenger':
            allp = network_length('province', prov, op, 'Passenger', status)['total_km']
            shared = network_length('province', prov, op, 'Freight and Passenger', status)['total_km']
            lines.append(f"\n*Includes track shared with freight trains. Dedicated passenger-only track: {fmt(allp - shared)} km.*")
        return "\n".join(lines)

    return ("I can answer questions like:\n- *How much track does Ontario have?*\n"
            "- *Which three subdivisions in BC are highest priority?*\n"
            "- *How much does Canadian Pacific operate?*\n- *How much passenger track is operational?*\n"
            "- *How reliable is the maintenance map?*")
