"""Jobs, tasks, tools and industry links, from O*NET."""
import csv,re,json,html,os,zipfile,glob,collections as C
from common import WORK,OUT as S,dump,vintage
zipfile.ZipFile(WORK+'/onet.zip').extractall(WORK+'/onet')
D=os.path.dirname(glob.glob(WORK+'/onet/**/Occupation Data.txt',recursive=True)[0])+'/'
def R(n): return list(csv.DictReader(open(D+n+'.txt',encoding='utf-8'),delimiter='\t',quoting=csv.QUOTE_NONE))
K='O*NET-SOC Code'
occ=R('Occupation Data'); J={o[K]:dict(c=o[K],t=o['Title'],d=o['Description']) for o in occ}
IND={}; proj={}
for i in '72 56 11 71 23 61 52 93 62 51 55 31 21 81 54 53 44 48 22 42'.split():
    h=open(f'{WORK}/industry/{i}.html').read()
    n=re.search(r'<option value="%s"[^>]*selected[^>]*>([^<]*)'%i,h) or re.search(r'<option value="%s"[^>]*>([^<]*)'%i,h)
    IND[i]=html.unescape(n[1].strip()); rows=0
    for r in h.split('<tr>')[1:]:
        p=re.search(r'Employed by this Industry"[^>]*>(?:<a[^>]*>)?\s*([^<]*)',r); c=re.search(r'data-title="Code" data-text="([\d.-]+)"',r)
        if not(p and c):continue
        rows+=1; soc=c[1][:7]; kids={x[:7] for x in re.findall(r'link/summary/([\d.-]+)',r)}|{soc}; pr=proj.setdefault(soc,{'i':{}}); [proj.__setitem__(k,pr) for k in kids]; pr['kids']=sorted(k for k in kids if k in {c[:7] for c in J})
        pr['i'][i]=html.unescape(p[1]).strip()
        g=re.search(r'Projected Growth[^>]*>.*?<div>([^<]+)</div></div>',r,re.S); o=re.search(r'Projected Job Openings[^>]*data-text="(\d+)"',r)
        if g:pr['g']=html.unescape(g[1]).strip()
        if o:pr['o']=int(o[1])
socs={c[:7] for c in J}
zone={r[K]:int(r['Job Zone']) for r in R('Job Zones')}
ft=C.defaultdict(dict)
for r in R('Task Ratings'):
    if r['Scale ID']=='FT': ft[r[K],r['Task ID']][int(r['Category'])]=float(r['Data Value'])
def med(d):
    s=sum(d.values());a=0
    for k in sorted(d):
        a+=d[k]
        if a>=s/2:return k
_g={r['DWA Element ID']:r['GWA Element ID'] for r in R('GWAs to IWAs to DWAs')};GW=C.defaultdict(list);[GW[r['Task ID']].append(_g[r['DWA Element ID']]) for r in R('Tasks to DWAs')]
tasks=C.defaultdict(list)
for r in R('Task Statements'):
    f=ft.get((r[K],r['Task ID'])); tasks[r[K]].append([r['Task'],med(f) if f and sum(f.values())>0 else 0,1 if r['Task Type']=='Core' else 0,GW[r['Task ID']]])
sw=C.defaultdict(list);names={};cats={}
for r in R('Software Skills'):
    n=names.setdefault(r['Workplace Example'],len(names)); c=cats.setdefault(r['Element Name'],len(cats))
    sw[r[K]].append((r['In Demand']=='Y',r['Hot Technology']=='Y',n,c))
rel=C.defaultdict(list)
for r in sorted(R('Related Occupations'),key=lambda r:int(r['Index'])):
    if r['Relatedness Tier'].startswith('Primary'): rel[r[K]].append(r['Related '+K])
rt=C.defaultdict(list)
for r in R('Sample of Reported Titles'): rt[r[K]].append(r['Reported Job Title'])
alt=C.defaultdict(list)
for r in R('Job Titles'): alt[r[K]].append(r['Job Title'])
ed=C.defaultdict(dict)
for r in R('Education'):
    if r['Element Name']=='Required Level of Education' and r['Data Value'] not in('','n/a'): ed[r[K]].setdefault(r['Scale ID'],{})[int(r['Category'])]=float(r['Data Value'])
EN={1:'Less than high school',2:'High school diploma',3:'Post-secondary certificate',4:'Some college',5:"Associate's degree",6:"Bachelor's degree",7:'Post-bachelor certificate',8:"Master's degree",9:"Post-master's certificate",10:'Professional degree',11:'Doctoral degree',12:'Post-doctoral training'}
W=['Spend Time Sitting','Spend Time Standing','Outdoors, Exposed to All Weather Conditions','E-Mail','Telephone Conversations','Deal With External Customers or the Public in General','Time Pressure','Importance of Being Exact or Accurate','Degree of Automation']
wc=C.defaultdict(dict);hrs=C.defaultdict(dict)
for r in R('Work Context'):
    if r['Scale ID']=='CX' and r['Element Name'] in W: wc[r[K]][W.index(r['Element Name'])]=round((float(r['Data Value'])-1)*25)
    if r['Element Name']=='Duration of Typical Work Week' and r['Scale ID']=='CTP': hrs[r[K]][int(r['Category'])]=round(float(r['Data Value']))
sch=C.defaultdict(dict)
for r in R('Work Context'):
    if r['Element Name']=='Work Schedules' and r['Scale ID']=='CTP': sch[r[K]][int(r['Category'])]=round(float(r['Data Value']))
core=[];codes=sorted(J);ix={c:i for i,c in enumerate(codes)};det=C.defaultdict(dict)
for c in codes:
    o=J[c];p=proj.get(c[:7],{})
    core.append([c,o['t'],zone.get(c,0),p.get('o',0),p.get('g',''),{k:v for k,v in p.get('i',{}).items()},len(p.get('kids',[1])),[x[2] for x in sorted(sw[c],key=lambda x:(-x[0],-x[1],x[2]))],[ix[x] for x in rel[c] if x in ix]])
    e=ed[c].get('RL') or ed[c].get('RQ') or {}
    e=sorted(e.items(),key=lambda x:-x[1])[:2]
    T=sorted(tasks[c],key=lambda t:(-t[1],-t[2]))
    det[c[:2]][c]=dict(d=o['d'],t=[[a,b,[x[4:] for x in g]] for a,b,_,g in T],q=sch[c] or None,s=[[x[2],x[3],2 if x[0] else 1 if x[1] else 0] for x in sorted(sw[c],key=lambda x:(-x[0],-x[1],x[2]))],r=rt[c][:10],e=[[EN[a],round(b)] for a,b in e if b>=5],w=[wc[c].get(i) for i in range(9)] if wc[c] else None,h=hrs[c] or None)
for f in glob.glob(S+'f??.json'): os.remove(f)
dump('jobs.json',core); dump('tools.json',list(names)); dump('meta.json',[dict(cats=list(cats),ind=IND)])
dump('titles.json',[[c,'|'.join(dict.fromkeys(rt[c]+alt[c]))] for c in codes])
for f,x in det.items(): dump(f'f{f}.json',[[c,v] for c,v in x.items()])
rm=open(glob.glob(WORK+'/onet/**/Read Me.txt',recursive=True)[0]).read()
v=re.search(r'O\*NET ([\d.]+) Database\s+(\w+ \d{4}) Release',rm)
g=re.search(r'\((20\d\d)-(20\d\d)\)',open(f'{WORK}/industry/62.html').read())
vintage(onet=v[1],onetDate=v[2],growth=[int(g[1]),int(g[2])])
print('jobs',len(core),'with tasks',sum(bool(tasks[c]) for c in codes),'tools',len(names),'industry links',sum(len(j[5]) for j in core))
