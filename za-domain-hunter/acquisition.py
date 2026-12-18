"""Operation Atelier: report from explicitly offered acquisition listings.
Offline, no scanning, no inferred availability, no automated purchases.
"""
import csv, html, json, re
from pathlib import Path
from urllib.parse import urlparse
from datetime import datetime, timezone
TARGET=1000
MIN_TRAFFIC=1000
MAX_TRAFFIC=5000
BUDGET=150
VALID_DOMAIN=re.compile(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.(?:co|org|net|web)\.za$',re.I)
def evaluate(row):
    domain=row.get('domain','').lower()
    link=row.get('listing_url','')
    url=urlparse(link)
    if not VALID_DOMAIN.fullmatch(domain) or url.scheme!='https' or not url.hostname or url.username or url.password or row.get('status')!='listed for sale':
        return None
    traffic=row.get('monthly_traffic'); price=row.get('price_zar'); age=row.get('age_years')
    valid=lambda x: type(x) in (int,float) and x>=0
    traffic=traffic if valid(traffic) else None
    price=price if valid(price) else None
    age=age if valid(age) else None
    match=traffic is not None and MIN_TRAFFIC<=traffic<=MAX_TRAFFIC
    affordable=price is not None and price<=BUDGET
    # Completeness rating, not a traffic or commercial quality measurement.
    rating=25+35*(traffic is not None)+20*(price is not None)+10*(age is not None)
    status='manual review needed' if match and affordable else 'outside budget' if match and price is not None else 'price unknown' if match else 'traffic unknown' if traffic is None else 'outside traffic range'
    return {**row,'domain':domain,'monthly_traffic':traffic,'price_zar':price,'age_years':age,
            'traffic_match':match,'within_budget':affordable,'evidence_completeness':rating,
            'review_status':status,'traffic_verification':'listing claim only; independent analytics not inspected',
            'availability_verification':'sale listing only; confirm with seller; not confirmed expired'}
def build_report(records):
    rows=[]; seen=set()
    for source in records:
        row=evaluate(source)
        if row and row['domain'] not in seen:
            seen.add(row['domain']); rows.append(row)
        if len(rows)>=TARGET: break
    rows.sort(key=lambda r:(not r['traffic_match'],not r['within_budget'],-r['evidence_completeness'],r['price_zar'] if r['price_zar'] is not None else float('inf')))
    return {'target':TARGET,'records_processed':len(rows),'target_shortfall':TARGET-len(rows),
            'reported_traffic_records':sum(r['monthly_traffic'] is not None for r in rows),
            'traffic_matches':sum(r['traffic_match'] for r in rows),
            'budget_and_traffic_matches':sum(r['traffic_match'] and r['within_budget'] for r in rows),
            'independently_verified_visits':0,'confirmed_expired':0,
            'input_type':'manually sourced public sale listings or authorized imports','rows':rows}
def render(report):
    esc=lambda x:html.escape('Unknown' if x is None else str(x),quote=True)
    heads=['Domain / source','Monthly traffic (reported)','Asking price (ZAR)','Age (years)','Evidence completeness /100','Review','Observed date','Evidence note']
    cells=[]
    for r in report['rows']:
        vals=[r['monthly_traffic'],r['price_zar'],r['age_years'],r['evidence_completeness'],r['review_status'],r.get('observed_date'),r.get('evidence_note')]
        cells.append('<tr><td><a href="'+esc(r['listing_url'])+'">'+esc(r['domain'])+'</a></td>'+''.join('<td>'+esc(v)+'</td>' for v in vals)+'</tr>')
    metrics={k:v for k,v in report.items() if k!='rows'}
    return '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Atelier acquisition report</title><style>body{font:16px system-ui;margin:24px;line-height:1.5}table{border-collapse:collapse;min-width:1000px}td,th{padding:10px;border-bottom:1px solid #ccc;text-align:left}main{overflow:auto}pre{white-space:pre-wrap}</style></head><body><h1>Operation Atelier — Acquisition listings</h1><p>Traffic is a marketplace claim, not independently verified. Ratings reflect evidence completeness only. No expiry or ownership transfer inferred.</p><pre>'+esc(json.dumps(metrics,indent=2))+'</pre><main><table><thead><tr>'+''.join('<th>'+esc(h)+'</th>' for h in heads)+'</tr></thead><tbody>'+''.join(cells)+'</tbody></table></main></body></html>'
def main():
    rows=json.loads(Path('data/marketplace_listings.json').read_text())
    report=build_report(rows)
    report['generated_at']=datetime.now(timezone.utc).isoformat()
    out=Path('acquisition-output');out.mkdir(exist_ok=True)
    (out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    (out/'index.html').write_text(render(report),encoding='utf-8')
    if report['rows']:
        with (out/'report.csv').open('w',newline='',encoding='utf-8') as f:
            cols=list(dict.fromkeys(k for r in report['rows'] for k in r))
            writer=csv.DictWriter(f,fieldnames=cols);writer.writeheader();writer.writerows(report['rows'])
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
if __name__=='__main__': main()
