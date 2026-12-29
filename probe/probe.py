import urllib.request, urllib.error, urllib.robotparser, urllib.parse, time, os, json, re
UA='Mozilla/5.0 (compatible; photo-community-bot/1.0; +https://photo-community.github.io/)'
T={'fmhome':['https://www.fmkorea.com/'],
'rwbbs':['https://bbs.ruliweb.com/best'],'rwm':['https://m.ruliweb.com/best'],'rwww':['https://www.ruliweb.com/'],
'nate':['https://www.nate.com/'],'natem':['https://m.nate.com/'],
'izhot':['https://www.instiz.net/hot.htm'],
'tq':['https://theqoo.net/hot?page=2'],
'dc':['https://gall.dcinside.com/board/lists/?id=dcbest&page=2&_dcbest=1'],
'c82':['https://www.82cook.com/entiz/enti.php?bn=15&page=2']}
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
        ok=rp.can_fetch('photo-community-bot',u) if s==200 else (s==404)
        x={'id':k,'url':u,'robots':s,'allowed':ok}
        if ok:
            time.sleep(2); s2,h2,b2,f=get(u)
            x.update(status=s2,size=len(b2),final=f,server=h2.get('Server'),ctype=h2.get('Content-Type'))
            open(f'out/{k}{i}.html','wb').write(b2)
        print(x); rep.append(x)
json.dump(rep,open('out/report.json','w'),ensure_ascii=False,indent=1)
