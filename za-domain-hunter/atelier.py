"""Operation Atelier: free, aggregate popularity benchmark and owned-site calibration.
Ranking is not visitor volume. No domain registration, ad-link discovery or probing.
"""
import csv, io, json, math, re, statistics, urllib.request, zipfile
from datetime import datetime, timezone
from pathlib import Path

TARGET=1000
SOURCE='https://tranco-list.eu/top-1m.csv.zip'
SUFFIX=re.compile(r'\.(co|org|net|web)\.za$',re.I)
def summarize(lines):
    counts={k:0 for k in ['co','org','net','web']}
    bands={k:0 for k in ['1-10000','10001-100000','100001-500000','500001-1000000']}
    seen=set()
    for row in csv.reader(lines):
        if len(row)!=2: continue
        try: rank=int(row[0])
        except ValueError: continue
        name=row[1].strip().lower()
        match=SUFFIX.search(name)
        if not match or name in seen or not 1<=rank<=1000000: continue
        seen.add(name)
        counts[match.group(1).lower()]+=1
        band='1-10000' if rank<=10000 else '10001-100000' if rank<=100000 else '100001-500000' if rank<=500000 else '500001-1000000'
        bands[band]+=1
        if len(seen)>=TARGET: break
    return {'records_processed':len(seen),'target':TARGET,'suffix_counts':counts,'rank_bands':bands,
            'reported_monthly_visits':0,'estimated_monthly_visits':0,'metric':'popularity rank only; not visits'}
def calibrate(rows):
    # Inputs must be analytics for sites that the operator owns or has permission to analyze.
    samples=[]
    for row in rows:
        if row.get('authorized','').lower()!='yes': continue
        try: rank=float(row['rank']); visits=float(row['monthly_visits'])
        except (KeyError,ValueError,TypeError): continue
        if math.isfinite(rank) and math.isfinite(visits) and rank>=1 and visits>=0:
            samples.append((math.log(rank), math.log1p(visits)))
    if len(samples)<30: return {'status':'insufficient authorized calibration data','samples':len(samples),'minimum':30}
    train=[s for i,s in enumerate(samples) if i%5!=0]
    test=[s for i,s in enumerate(samples) if i%5==0]
    x,y=zip(*train)
    if statistics.variance(x)==0: return {'status':'insufficient rank variation','samples':len(samples)}
    slope,intercept=statistics.linear_regression(x,y)
    errors=sorted(abs(b-(intercept+slope*a)) for a,b in test)
    return {'status':'experimental holdout evaluation','samples':len(samples),'holdout':len(test),
            'median_multiplicative_error':round(math.exp(statistics.median(errors)),2),
            'note':'Exploratory calibration only. No external-domain visit predictions published.'}
def main():
    out=Path('atelier-output');out.mkdir(exist_ok=True)
    report={'retrieved_at':datetime.now(timezone.utc).isoformat(),'source':SOURCE}
    try:
        req=urllib.request.Request(SOURCE,headers={'User-Agent':'OperationAtelier/1.0 public dataset research'})
        with urllib.request.urlopen(req,timeout=60) as response:
            payload=response.read(30_000_001)
        if len(payload)>30_000_000: raise ValueError('download exceeds size limit')
        with zipfile.ZipFile(io.BytesIO(payload)) as z:
            files=[i for i in z.infolist() if i.filename.endswith('.csv')]
            if len(files)!=1 or files[0].file_size>100_000_000: raise ValueError('unexpected archive')
            with z.open(files[0]) as raw:
                report.update(summarize(io.TextIOWrapper(raw,encoding='utf-8')))
        report['feed_status']='retrieved'
    except Exception as e:
        report.update({'feed_status':'unavailable','error':str(e),'records_processed':0,'target':TARGET})
    path=Path('data/authorized_analytics.csv')
    if path.exists():
        with path.open(newline='',encoding='utf-8') as f: report['calibration']=calibrate(csv.DictReader(f))
    else: report['calibration']=calibrate([])
    (out/'summary.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
if __name__=='__main__': main()
