"""Manual due-diligence queue for explicit domain sale listings; no transactions."""
import csv,html,json,math
from pathlib import Path
from datetime import date,datetime,timezone
from acquisition import build_report
CHECKS=('seller_authority','registrar_transfer','historical_evidence','analytics_evidence','trademark_review','total_price_confirmed','buyer_approval')
def queue(records, reviews, today):
    report=build_report(records)
    rows=[]
    for r in report['rows']:
        review=reviews.get(r['domain'],{})
        checks=review.get('checks',{})
        complete=[k for k in CHECKS if checks.get(k) is True]
        try:
            days=(today-date.fromisoformat(r['observed_date'])).days
        except (ValueError,KeyError,TypeError): days=None
        fresh=days is not None and 0<=days<=7
        # Listing age is not a founding year.
        age=r.get('age_years')
        approximate_year=today.year-int(age) if age is not None and math.isfinite(age) else None
        age_hint=approximate_year is not None and 2008<=approximate_year<=2015
        ready=fresh and r['traffic_match'] and r['within_budget'] and len(complete)==len(CHECKS)
        rows.append({'domain':r['domain'],'seller_listing':r['listing_url'],
            'reported_monthly_traffic':r['monthly_traffic'],'asking_price_zar':r['price_zar'],
            'approximate_age_year':approximate_year,'age_window_hint':age_hint,
            'historical_source':review.get('historical_source') or None,
            'listing_observed_date':r['observed_date'],'checks_completed':len(complete),
            'remaining_checks':[k for k in CHECKS if k not in complete],
            'decision':'manual checkout review only' if ready else 'hold; missing evidence or outside criteria',
            'fresh_listing_record':fresh})
    return {'inventory_target':1000,'records_reviewed':len(rows),'manual_checkout_reviews':sum(r['decision']=='manual checkout review only' for r in rows),'purchases_attempted':0,'rows':rows}
def main():
    records=json.loads(Path('data/marketplace_listings.json').read_text())
    # Review evidence is not stored on the public branch. This run deliberately starts unapproved.
    report=queue(records,{},datetime.now(timezone.utc).date())
    out=Path('purchase-review-output');out.mkdir(exist_ok=True)
    (out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    fields=['domain','seller_listing','reported_monthly_traffic','asking_price_zar','approximate_age_year','age_window_hint','historical_source','listing_observed_date','checks_completed','remaining_checks','decision','fresh_listing_record']
    with (out/'review.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(report['rows'])
    template={r['domain']:{'historical_source':'','checks':{k:False for k in CHECKS}} for r in report['rows']}
    (out/'private-review-template.json').write_text(json.dumps(template,indent=2),encoding='utf-8')
    esc=lambda s:html.escape('Unknown' if s is None else str(s),quote=True)
    rows=''.join('<tr><td><a href="'+esc(r['seller_listing'])+'">'+esc(r['domain'])+'</a></td>'+''.join('<td>'+esc(r[k])+'</td>' for k in ['reported_monthly_traffic','asking_price_zar','approximate_age_year','checks_completed','decision'])+'</tr>' for r in report['rows'])
    (out/'index.html').write_text('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Atelier purchase review</title><style>body{font:16px system-ui;margin:20px}main{overflow:auto}td,th{padding:10px;border-bottom:1px solid #aaa;text-align:left}</style><h1>Purchase review</h1><p>Sale listings only. Traffic is reported, not independently verified; approximate year derives from listing age, not establishment evidence. Nothing is purchased automatically.</p><main><table><tr><th>Listing</th><th>Monthly traffic</th><th>Asking price ZAR</th><th>Approx. age year</th><th>Checks completed /7</th><th>Decision</th></tr>'+rows+'</table></main>',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
if __name__=='__main__':main()
