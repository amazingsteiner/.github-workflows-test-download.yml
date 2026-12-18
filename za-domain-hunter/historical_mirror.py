"""Historical market benchmark from a dated public snapshot."""
import urllib.request, hashlib, json, io, csv
from pathlib import Path
from historical import aggregate
SOURCE='https://gist.github.com/addyosmani/ea3856bbdd8b2eeb5cf990787983790c/raw/293d9e8dd1799369113798c4511a0370b3d7f9ac/top10k.txt'
def main():
    out=Path('historical-mirror-output');out.mkdir(exist_ok=True)
    report={'period':'late 2015 (publisher description)','source':SOURCE,'scope':'historical popularity, not visits or expiry','status':'unavailable'}
    try:
        with urllib.request.urlopen(SOURCE,timeout=30) as r: data=r.read(2_000_001)
        if len(data)>2_000_000: raise ValueError('size limit')
        names=data.decode('utf-8-sig').splitlines()
        if len(names)<9000 or len(names)>11000 or names[0].strip().lower()!='google.com': raise ValueError('unexpected snapshot format')
        lines=io.StringIO()
        w=csv.writer(lines)
        for n,name in enumerate(names,1):w.writerow([n,name.strip()])
        lines.seek(0)
        records=json.loads(Path('data/marketplace_listings.json').read_text())
        offered={r['domain']:r['listing_url'] for r in records if r.get('status')=='listed for sale'}
        report.update(aggregate(lines,offered))
        report['status']='retrieved'
        report['global_ranked_rows']=len(names)
        report['sha256']=hashlib.sha256(data).hexdigest()
        report['matched_sale_sources']={d:offered[d] for d in report['explicit_sale_listing_ranks']}
    except Exception as e: report['error']=str(e)
    (out/'summary.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))
    if report['status']!='retrieved': raise SystemExit(1)
if __name__=='__main__':main()
