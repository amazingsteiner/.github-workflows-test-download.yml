"""Evidence report for authorized domain-list exports."""
import csv, json, re, html
from pathlib import Path
from datetime import datetime, timezone, date

FIELDS = ['domain','source','observed_date','listing_status','estimated_monthly_visits','traffic_source','traffic_date','referring_domains','registration_price_zar','registrar_confirmed','rights_review']
PATTERN = re.compile(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.(?:co|org|net|web)\.za', re.I)
def number(value):
    try:
        n=int(value)
        return n if n>=0 else None
    except (ValueError,TypeError): return None
def age(value,today):
    try: return (today-date.fromisoformat(value)).days
    except (ValueError,TypeError): return None
def evaluate(row,today):
    r={k:(row.get(k) or '').strip() for k in FIELDS}
    r['domain']=r['domain'].lower()
    if not PATTERN.fullmatch(r['domain']) or not r['source']: return None
    for k in ('estimated_monthly_visits','referring_domains','registration_price_zar'): r[k]=number(r[k])
    if not r['traffic_source'] or age(r['traffic_date'],today) is None: r['estimated_monthly_visits']=None
    days=age(r['observed_date'],today)
    r['listing_age_days']=days
    checked=days is not None and 0<=days<=1 and r['registrar_confirmed'].lower()=='yes' and r['listing_status'].lower()=='available'
    r['availability']='recent registrar confirmation' if checked else 'unverified; recheck at registrar'
    traffic_age=age(r['traffic_date'],today)
    r['traffic_evidence']='unknown' if r['estimated_monthly_visits'] is None else ('stale estimate' if not 0<=traffic_age<=30 else 'recent third-party estimate')
    r['review_status']='eligible for manual review' if checked and r['rights_review'].lower()=='cleared' and r['traffic_evidence']=='recent third-party estimate' and r['estimated_monthly_visits']>=1000 and r['registration_price_zar'] is not None and r['registration_price_zar']<=150 else 'insufficient evidence'
    return r
def main():
    today=datetime.now(timezone.utc).date()
    rows=[]; seen=set()
    with open('data/candidates.csv',newline='',encoding='utf-8-sig') as f:
        for raw in csv.DictReader(f):
            r=evaluate(raw,today)
            if r and r['domain'] not in seen: rows.append(r); seen.add(r['domain'])
    rows.sort(key=lambda r:(r['review_status']!='eligible for manual review',-(r['estimated_monthly_visits'] if r['estimated_monthly_visits'] is not None else -1),r['domain']))
    out=Path('output'); out.mkdir(exist_ok=True)
    summary={'as_of':str(today),'candidates':len(rows),'with_traffic_estimates':sum(r['estimated_monthly_visits'] is not None for r in rows),'recent_registrar_confirmations':sum(r['availability']=='recent registrar confirmation' for r in rows),'eligible_for_manual_review':sum(r['review_status']=='eligible for manual review' for r in rows)}
    (out/'report.json').write_text(json.dumps({**summary,'rows':rows},indent=2),encoding='utf-8')
    cols=FIELDS+['listing_age_days','availability','traffic_evidence','review_status']
    with (out/'report.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=cols); w.writeheader(); w.writerows(rows)
    esc=lambda v:html.escape('Unknown' if v is None or v=='' else str(v))
    fields=['domain','availability','estimated_monthly_visits','traffic_evidence','review_status','source']
    table=''.join('<tr>'+''.join('<td>'+esc(r[k])+'</td>' for k in fields)+'</tr>' for r in rows)
    (out/'index.html').write_text('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>ZA Domain Hunter</title><style>body{font:16px system-ui;padding:20px}table{border-collapse:collapse}td,th{padding:12px;border:1px solid #bbb}main{overflow:auto}</style><h1>ZA Domain Hunter</h1><p>Historical evidence only; estimates are not measured visits.</p><pre>'+esc(json.dumps(summary,indent=2))+'</pre><main><table><tr>'+''.join('<th>'+esc(k)+'</th>' for k in fields)+'</tr>'+table+'</table></main></html>',encoding='utf-8')
    print(json.dumps(summary,indent=2))
if __name__=='__main__': main()
