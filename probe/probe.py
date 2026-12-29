import urllib.request, urllib.error, urllib.robotparser, urllib.parse, time, os, json, re
UA='Mozilla/5.0 (compatible; photo-community-bot/1.0; +https://photo-community.github.io/)'
T={'fmhome':['https://www.fmkorea.com/'],'nate':['https://www.nate.com/'],'rw':['https://bbs.ruliweb.com/best']}
def allowed(txt,path,agent='photo-community-bot'):
    groups=[];cur=None;last=None
    for l in txt.splitlines():
        l=l.split('#')[0].strip()
        if ':' not in l: continue
        k,v=[x.strip() for x in l.split(':',1)];k=k.lower()
        if k=='user-agent':
            if last!='ua': cur=([],[]);groups.append(cur)
            cur[0].append(v.lower());last='ua'
        elif k in('allow','disallow') and cur: cur[1].append((k,v));last='r'
        else: last='x' if cur and last!='ua' else last
    g=[r for a,rs in groups if agent in a for r in rs] or [r for a,rs in groups if '*' in a for r in rs]
    best=(-1,True)
    for k,v in g:
        if v and re.match(re.escape(v).replace(r'\*','.*').replace(r'\$','$'),path): best=max(best,(len(v),k=='allow'))
    return best[1]
def get(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':UA,'Accept-Language':'ko'}),timeout=25)
        return r.status,dict(r.headers),r.read(),r.url
    except urllib.error.HTTPError as e: return e.code,dict(e.headers),e.read(),u
    except Exception as e: return 0,{},repr(e).encode(),u
os.makedirs('out',exist_ok=True); rep=[]
for k,us in T.items():
    root='{0.scheme}://{0.netloc}'.format(urllib.parse.urlparse(us[0]))
    s,h,b,_=get(root+'/robots.txt'); open(f'out/{k}.robots.txt','wb').write(b[:20000])
    rp=urllib.robotparser.RobotFileParser(); rp.parse(b.decode('utf-8','replace').splitlines() if s==200 else [])
    for i,u in enumerate(us):
        ok=allowed(b.decode('utf-8','replace'),u[len(root):]) if s==200 else (s==404)
        x={'id':k,'url':u,'robots':s,'allowed':ok}
        if ok:
            time.sleep(2); s2,h2,b2,f=get(u)
            x.update(status=s2,size=len(b2),final=f,server=h2.get('Server'),ctype=h2.get('Content-Type'))
            open(f'out/{k}{i}.html','wb').write(b2)
        print(x); rep.append(x)
json.dump(rep,open('out/report.json','w'),ensure_ascii=False,indent=1)
