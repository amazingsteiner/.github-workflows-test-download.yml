"""Operation Atelier: free, aggregate popularity benchmark and owned-site calibration.
Ranking is not visitor volume. No domain registration, ad-link discovery or probing.
"""
import csv, io, json, math, re, statistics, urllib.request, zipfile
import hashlib, html, os
from urllib.parse import urlparse
from html.parser import HTMLParser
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
def evidence(report):
    records=[
        {'label':'Tranco popularity dataset','url':SOURCE,'status':'retrieved' if report.get('feed_status')=='retrieved' else 'unavailable','scope':'Aggregate popularity, not monthly visits'},
        {'label':'Tranco methodology','url':'https://tranco-list.eu/','status':'reference only','scope':'Ranking documentation'},
        {'label':'ZARC registry','url':'https://registry.net.za/','status':'reference only; no lookup performed','scope':'Registration status guidance'},
        {'label':'Wayback Machine','url':'https://web.archive.org/','status':'reference only; no lookup performed','scope':'Historical archive guidance'}
    ]
    resolved=report.get('dataset_url','')
    if resolved and resolved!=SOURCE and urlparse(resolved).scheme=='https' and urlparse(resolved).hostname=='tranco-list.eu':
        records.append({'label':'Resolved dataset snapshot','url':resolved,'status':'retrieved','scope':'Exact source URL returned during download'})
    repo=os.environ.get('GITHUB_REPOSITORY','')
    run=os.environ.get('GITHUB_RUN_ID','')
    if re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repo) and run.isdigit():
        records.append({'label':'GitHub execution logs','url':f'https://github.com/{repo}/actions/runs/{run}','status':'run reference','scope':'Reproducibility'})
    return records

def render_report(report):
    esc=lambda v:html.escape(str(v),quote=True)
    links=''.join('<tr><td><a href="'+esc(item['url'])+'">'+esc(item['label'])+'</a></td><td>'+esc(item['status'])+'</td><td>'+esc(item['scope'])+'</td></tr>' for item in report['evidence_links'])
    metrics=''.join('<tr><th>'+esc(k)+'</th><td>'+esc(v)+'</td></tr>' for k,v in [('Records processed',report.get('records_processed',0)),('Target',report.get('target',TARGET)),('Retrieval timestamp',report['retrieved_at']),('Monthly visits','Unknown; no visitor data acquired'),('Expired domains','Not verified'),('Dataset SHA-256',report.get('dataset_sha256','Unavailable')),('Source status',report.get('feed_status','Unknown'))])
    return '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Operation Atelier — Evidence report</title><style>body{font:16px system-ui;margin:24px auto;max-width:960px;padding:0 16px;line-height:1.5}table{width:100%;border-collapse:collapse}td,th{text-align:left;vertical-align:top;border-bottom:1px solid #aaa;padding:10px;overflow-wrap:anywhere}a{color:inherit;text-decoration:underline}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style></head><body><h1>Operation Atelier</h1><p>Aggregate popularity research. No measured visits or confirmed expiry claims.</p><h2>Results</h2><table>'+metrics+'</table><h2>Verification sources</h2><table><thead><tr><th>Source</th><th>Status</th><th>Scope</th></tr></thead><tbody>'+links+'</tbody></table><h2>Distribution and calibration</h2><pre>'+esc(json.dumps({k:report.get(k) for k in ('suffix_counts','rank_bands','calibration')},indent=2))+'</pre></body></html>'

def verify_report(report, rendered):
    class Links(HTMLParser):
        def __init__(self):
            super().__init__(); self.urls=[]
        def handle_starttag(self, tag, attrs):
            if tag=='a': self.urls.append(dict(attrs).get('href'))
    parser=Links(); parser.feed(rendered)
    expected=[item['url'] for item in report['evidence_links']]
    if parser.urls!=expected or not all(urlparse(u).scheme=='https' for u in expected):
        raise ValueError('Evidence links do not match report')
    if report.get('feed_status')=='retrieved':
        if not re.fullmatch(r'[0-9a-f]{64}',report.get('dataset_sha256','')):
            raise ValueError('Dataset fingerprint missing')
        if sum(report['suffix_counts'].values())!=report['records_processed'] or sum(report['rank_bands'].values())!=report['records_processed']:
            raise ValueError('Aggregate counts inconsistent')
    print(f'Verified {len(expected)} HTML evidence links and report consistency')

def main():
    out=Path('atelier-output');out.mkdir(exist_ok=True)
    report={'retrieved_at':datetime.now(timezone.utc).isoformat(),'source':SOURCE}
    try:
        req=urllib.request.Request(SOURCE,headers={'User-Agent':'OperationAtelier/1.0 public dataset research'})
        with urllib.request.urlopen(req,timeout=60) as response:
            payload=response.read(30_000_001)
            report['dataset_url']=response.geturl()
        if len(payload)>30_000_000: raise ValueError('download exceeds size limit')
        report['dataset_sha256']=hashlib.sha256(payload).hexdigest()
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
    report['evidence_links']=evidence(report)
    rendered=render_report(report)
    verify_report(report,rendered)
    (out/'index.html').write_text(rendered,encoding='utf-8')
    (out/'summary.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))
if __name__=='__main__': main()
