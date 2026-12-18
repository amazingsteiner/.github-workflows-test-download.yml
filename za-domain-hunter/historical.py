"""Atelier historical aggregate market benchmark, plus explicitly offered listings."""
import collections,csv,hashlib,html,io,json,lzma,re,urllib.request
from urllib.parse import urljoin,urlsplit
from html.parser import HTMLParser
from pathlib import Path
BASE='https://toplists.net.in.tum.de/archive/alexa/'
YEARS=range(2009,2016)
PATTERN=re.compile(r'^alexa-top1m-(20[0-9]{2})-([0-9]{2})-([0-9]{2})[^/]*\.csv\.xz$')
SUFFIX=re.compile(r'\.(co|org|net|web)\.za$',re.I)
class Links(HTMLParser):
    def __init__(self):
        super().__init__();self.names=[]
    def handle_starttag(self,tag,attrs):
        if tag!='a': return
        u=urlsplit(urljoin(BASE,dict(attrs).get('href') or ''))
        if u.scheme=='https' and u.netloc=='toplists.net.in.tum.de' and u.path.startswith('/archive/alexa/'):
            name=u.path.rsplit('/',1)[-1]
            if PATTERN.fullmatch(name): self.names.append(name)
def sample_files(names):
    by_year=collections.defaultdict(list)
    for name in set(names):
        m=PATTERN.fullmatch(name)
        if m and int(m[1]) in YEARS: by_year[int(m[1])].append(name)
    return [sorted(by_year[y])[len(by_year[y])//2] for y in YEARS if by_year[y]]
def retrieve(url,limit):
    req=urllib.request.Request(url,headers={'User-Agent':'Atelier historical aggregate research/1.0'})
    with urllib.request.urlopen(req,timeout=20) as response:
        data=response.read(limit+1)
    if len(data)>limit: raise ValueError('size limit exceeded')
    return data
def aggregate(lines,offered=()):
    counts=collections.Counter(); bands=collections.Counter(); matches={}
    offered=set(offered)
    for row in csv.reader(lines):
        if len(row)!=2: continue
        try: rank=int(row[0])
        except ValueError: continue
        name=row[1].strip().lower();m=SUFFIX.search(name)
        if not m or not 1<=rank<=1_000_000: continue
        counts[m[1].lower()]+=1
        bands['1-10000' if rank<=10000 else '10001-100000' if rank<=100000 else '100001-500000' if rank<=500000 else '500001-1000000']+=1
        if name in offered: matches[name]=min(rank,matches.get(name,rank))
    return {'suffix_counts':dict(counts),'rank_bands':dict(bands),'za_ranked_rows':sum(counts.values()),'explicit_sale_listing_ranks':matches}
def main():
    report={'project':'Operation Atelier historical benchmark','archive':BASE,'methodology':'https://toplists.github.io/','requested_years':'2008–2015','coverage_note':'2008 unavailable; 2009–2015 sample availability varies. Ranked appearance is not establishment date. Rank is not monthly visits.','snapshots':[]}
    try:
        listings=json.loads(Path('data/marketplace_listings.json').read_text())
    except (OSError,ValueError): listings=[]
    offered={r['domain']:r['listing_url'] for r in listings if r.get('status')=='listed for sale' and r.get('domain') and r.get('listing_url','').startswith('https://')}
    report['explicit_sale_listing_count']=len(offered)
    try:
        parser=Links();parser.feed(retrieve(BASE,12_000_000).decode('utf-8',errors='replace'))
        chosen=sample_files(parser.names)
        report['archive_index_status']='retrieved'
        report['selected_snapshots']=len(chosen)
    except Exception as exc:
        report['archive_index_status']='unavailable';report['archive_index_error']=str(exc);chosen=[]
    for name in chosen:
        url=urljoin(BASE,name)
        item={'source_url':url,'date':PATTERN.fullmatch(name)[1]+'-'+PATTERN.fullmatch(name)[2]+'-'+PATTERN.fullmatch(name)[3]}
        try:
            payload=retrieve(url,16_000_000)
            with lzma.LZMAFile(io.BytesIO(payload)) as f: raw=f.read(100_000_001)
            if len(raw)>100_000_000: raise ValueError('decompressed size limit exceeded')
            item.update(aggregate(io.StringIO(raw.decode('utf-8',errors='replace')),offered))
            item['sha256']=hashlib.sha256(payload).hexdigest();item['status']='retrieved'
        except Exception as exc: item['status']='unavailable';item['error']=str(exc)
        report['snapshots'].append(item)
    report['successful_snapshots']=sum(i['status']=='retrieved' for i in report['snapshots'])
    report['ranked_observations']=sum(i.get('za_ranked_rows',0) for i in report['snapshots'])
    report['sale_listing_comparison']=[{'domain':d,'listing_url':u,'historical_observations':[{'date':i['date'],'rank':i['explicit_sale_listing_ranks'][d],'source_url':i['source_url']} for i in report['snapshots'] if d in i.get('explicit_sale_listing_ranks',{})]} for d,u in offered.items()]
    out=Path('historical-output');out.mkdir(exist_ok=True)
    (out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    esc=lambda x:html.escape(str(x),quote=True)
    link=lambda u,l:'<a href="'+esc(u)+'">'+esc(l)+'</a>'
    rows=''.join('<tr><td>'+link(i['source_url'],i['date'])+'</td><td>'+esc(i['status'])+'</td><td>'+esc(i.get('za_ranked_rows','Unknown'))+'</td></tr>' for i in report['snapshots'])
    sales=''.join('<li>'+link(r['listing_url'],r['domain'])+': '+esc(r['historical_observations'])+'</li>' for r in report['sale_listing_comparison'])
    (out/'index.html').write_text('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Atelier historical report</title><style>body{font:16px system-ui;max-width:900px;margin:24px auto;padding:16px}td,th{padding:8px;text-align:left}pre{white-space:pre-wrap}</style><h1>Historical benchmark</h1><p>'+esc(report['coverage_note'])+'</p><p>'+link(BASE,'Archive')+'</p><p>Ranked observations: '+str(report['ranked_observations'])+'</p><p>Archive status: '+esc(report['archive_index_status'])+'</p><table><tr><th>Snapshot</th><th>Status</th><th>ZA observations</th></tr>'+rows+'</table><h2>Explicit sale listing comparison</h2><ul>'+sales+'</ul>',encoding='utf-8')
    print(json.dumps(report,indent=2))
if __name__=='__main__': main()
