"""Workers and jobs by state, county and ZIP code, from the Census Bureau and BLS.

County shapes, names and the county of each ZIP code are fixed until the next census redraw,
so they are read from the files already in the site.
"""
import json,csv,re,io,glob,os,zipfile,collections as C
from common import WORK,OUT as S,dump,load,vintage
FL=[11,13,15,17,19,21,23,25,27,29,31,33,35,37,39,41,43,45,47,49,51,53]
LN=[[5],[6],[8],[9],[10],[12],[13],[14],[15],[16],[20],[21],[24],[25],[26],[28],[29],[31],[32],[33],[35],[36,37]]
IL=['11','21','22','23','31','42','44','48','51','52','53','54','55','56','61','62','71','72','81','93']
QF={'31':'31_33','44':'44_45','48':'48_49','93':'92'}
acs={}
with open(WORK+'/acs.dat') as f:
    h=next(f).strip().split('|');e=[h.index('C24010_E%03d'%i) for i in range(1,74)]
    for l in f:
        g=l[:l.index('|')]
        if g[:9] not in('0100000US','0400000US','0500000US','860Z200US'):continue
        r=l.rstrip('\n').split('|');v=[int(float(r[i] or 0)) for i in e]
        a=[sum(v[n-1]+v[n+35] for n in L) for L in LN]
        assert abs(sum(a)-v[0])<=0,(g,sum(a),v[0])
        acs[g]=[v[0]]+a
q=C.defaultdict(lambda:[None]*21)
for k,i in enumerate(['10']+IL):
    s=C.defaultdict(int);bad=set()
    for x in csv.DictReader(open(f'{WORK}/qcew/{QF.get(i,i)}.csv')):
        a=x['area_fips']
        if i=='10':
            if x['own_code']=='0' and x['agglvl_code'] in('10','50','70'): s[a]=int(x['annual_avg_emplvl'])
            continue
        if x['agglvl_code'] not in('14','54','74') or x['own_code'] not in '1235':continue
        s[a]+=int(x['annual_avg_emplvl'])
        if x['disclosure_code']=='N' and (x['own_code']=='5' or (i=='93' and a!='US000')): bad.add(a)
    for a,v in s.items(): q[a][k]=None if a in bad else v
cty=load('counties.json');st=load('states.json')
miss=[a for a,*_ in cty if '0500000US'+a not in acs]
assert not miss,f'counties missing from the Census file: {miss[:9]}'
dump('places.json',[['US',acs['0100000US'],q['US000']]]+[[a,acs['0400000US'+a],q[a+'000']] for a,*_ in st]+[[a,acs.get('0500000US'+a),q[a] if a in q else None] for a,*_ in cty])
# ZIP codes
for f in sorted(glob.glob(S+'z?.json')):
    n=os.path.basename(f);rows=[]
    for z,c,_ in load(n):
        a=acs.get('860Z200US'+z);rows.append([z,c,a if a and a[0] else None])
    dump(n,rows)
# jobs by state
core=json.load(open(S+'jobs.json'));op={};
for j in core: op.setdefault(j[0][:7],j[3]/max(1,j[6]))
soc=sorted(op)
W=C.Counter();N=C.Counter()
with zipfile.ZipFile(WORK+'/pums.zip') as z:
    for n in z.namelist():
        if not n.endswith('.csv'):continue
        with z.open(n) as f:
            t=io.TextIOWrapper(f,encoding='latin1',newline='');h=next(t).strip().replace('"','').split(',')
            o,e,w,p=(h.index(k) for k in('SOCP','ESR','PWGTP','POWSP'));s=h.index('STATE' if 'STATE' in h else 'ST')
            for l in t:
                r=l.split(',')
                if r[e].strip('"') not in('1','2'):continue   # civilians with a job
                a=r[p].strip('"') or r[s].strip('"');a=a[-2:] if len(a)==3 and a[0]=='0' else a.zfill(2)
                k=(r[o].strip('" '),a);W[k]+=int(r[w].strip('"'));N[k]+=1
P=[[a,b,v,N[a,b]] for (a,b),v in W.items()];occ=C.defaultdict(dict)
for o,s,w,n in P: occ[o.strip()][s]=(w,n)
def pat(o):
    o=o.replace('Y','X');o=re.sub(r'X+$',lambda m:'.'*len(m[0]),o);return re.compile('^'+o[:2]+'-'+o[2:].replace('X','.')+'$')
own={};
for o in occ:
    if len(o)<6 or not o[:2].isdigit():continue
    ks=[s for s in soc if pat(o).match(s)]
    if not ks:
        L=len(o.rstrip('0XY'))
        for cut in range(min(L,5),2,-1):
            ks=[x for x in soc if x.replace('-','')[:cut]==o[:cut]]
            if ks:break
    if o=='291240': ks+=[x for x in soc if x[:6]=='29-122']
    sp=6-len(re.sub('[XY0]+$','',o))
    for s in ks:
        if s not in own or sp<own[s][1]: own[s]=(o,sp)
grp=C.defaultdict(list)
for s,(o,_) in own.items():grp[o].append(s)
sl=[a for a,*_ in st];res=[]
for o,ss in grp.items():
    t=sum(max(op[s],1) for s in ss)
    v=[ (occ[o].get(a,(0,0))[0] if occ[o].get(a,(0,0))[1]>=15 else (None if occ[o].get(a) else 0)) for a in sl]
    raw=sum(x[0] for k,x in occ[o].items() if k in sl)
    res.append([{s:round(max(op[s],1)/t,4) for s in ss},raw,v])
dump('stjobs.json',res)
f=json.load(open(WORK+'/found.json'));y=int(re.search(r'summary_file/(\d+)',f['acs']['url'])[1])
vintage(acs=[y-4,y],qcew=int(re.search(r'/api/(\d+)/',f['qcew']['url'])[1]))
print('workers',acs['0100000US'][0],'payroll jobs',q['US000'][0],'job groups by state',len(res))
