"""PERM, H-1B and prevailing wage filings, and official wage levels, from the Labor Department."""
import re,json,csv,collections as C,os,glob,zipfile,datetime,statistics,unicodedata
from python_calamine import CalamineWorkbook
from common import WORK,OUT as S,dump,load,vintage
COLS={
  'perm':'CASE_NUMBER CASE_STATUS DECISION_DATE JOB_OPP_PWD_NUMBER PWD_SOC_CODE JOB_TITLE JOB_OPP_WAGE_FROM JOB_OPP_WAGE_PER PRIMARY_WORKSITE_COUNTY PRIMARY_WORKSITE_STATE PRIMARY_WORKSITE_POSTAL_CODE'.split(),
  'lca':'CASE_NUMBER CASE_STATUS VISA_CLASS SOC_CODE JOB_TITLE WAGE_RATE_OF_PAY_FROM WAGE_UNIT_OF_PAY WORKSITE_COUNTY WORKSITE_STATE WORKSITE_POSTAL_CODE PW_WAGE_LEVEL'.split(),
  'pw':'CASE_NUMBER CASE_STATUS VISA_CLASS JOB_TITLE SUPERVISE_OTHER_EMP REQUIRED_EDUCATION_LEVEL REQUIRED_EXPERIENCE REQUIRED_EXPERIENCE_MONTHS SPEC_REQ_LICENSE_CERT SPEC_REQ_OTHER PWD_SOC_CODE O_NET_CODE PWD_WAGE_RATE PWD_UNIT_OF_PAY PWD_OES_WAGE_LEVEL PWD_WAGE_SOURCE PRIMARY_WORKSITE_STATE PRIMARY_WORKSITE_COUNTY PRIMARY_WORKSITE_POSTAL_CODE DETERMINATION_DATE COVERED_BY_ACWIA'.split(),
}
def T(k):
    """All rows of one program, newest file first, one row per case."""
    seen=set();out=[]
    for f in sorted(glob.glob(f'{WORK}/{k}_*.xlsx'),reverse=True):
        it=CalamineWorkbook.from_path(f).get_sheet_by_index(0).iter_rows();h=[str(x) for x in next(it)]
        miss=[c for c in COLS[k] if c not in h]
        if miss:raise SystemExit(f'{os.path.basename(f)} no longer has these columns: {miss}')
        ix=[h.index(c) for c in COLS[k]]
        for r in it:
            if r[ix[0]] in seen:continue
            seen.add(r[ix[0]]);out.append(tuple(r[i] for i in ix))
    print(k,len(out),'cases',flush=True)
    return {n:i for i,n in enumerate(COLS[k])},out
zipfile.ZipFile(WORK+'/wages.zip').extractall(WORK+'/wages')
WD=os.path.dirname(glob.glob(WORK+'/wages/**/ALC_Export.csv',recursive=True)[0])+'/'
st=load('states.json');AB={a[3]:a[0] for a in st};NM={a[1].upper():a[0] for a in st}
cty=load('counties.json')
plain=lambda n:unicodedata.normalize('NFKD',n).encode('ascii','ignore').decode()
def nz(n): return re.sub(r'[^A-Z]','',re.sub(r"\b(COUNTY|PARISH|BOROUGH|CENSUS AREA|MUNICIPALITY|PLANNING REGION|CITY AND)\b",'',n.upper().replace('SAINT ','ST ').replace('ST. ','ST ')))
CN={}
for f,n,_ in cty:
    n=plain(n);CN[f[:2],re.sub(r'[^A-Z]','',n.upper())]=f;CN.setdefault((f[:2],nz(n)),f)
Z={}
for f in glob.glob(S+'z?.json'):
    for z,c,_ in json.load(open(f)):Z[z]=c
def loc(z,cn,s):
    z=str(z).split('.')[0].strip()[:5].zfill(5) if str(z).strip() else ''
    if not z.isdigit():z=''
    s=str(s).strip().upper();sf=AB.get(s) or NM.get(s)
    c=Z.get(z)
    if c and sf and c[:2]!=sf:c=None
    if not c and sf:
        n=plain(str(cn)).upper();c=CN.get((sf,re.sub(r'[^A-Z]','',n))) or CN.get((sf,nz(n)))
    if c is None:z='' if not sf else z
    return z if c else '',c,sf or (c and c[:2])
M={'YEAR':1,'ANNUAL':1,'HOUR':2080,'HOURLY':2080,'WEEK':52,'BI-WEEKLY':26,'MONTH':12}
def ann(v,u):
    try:v=float(str(v).replace(',','').replace('$',''))
    except:return None
    m=M.get(str(u).strip().upper());
    if not m:return None
    v*=m;return v if 12000<=v<=3e6 else None
def med(a,q=.5):
    a=sorted(a);p=(len(a)-1)*q;i=int(p);return round(a[i]+(a[min(i+1,len(a)-1)]-a[i])*(p-i)) if len(a)>=3 else None
def soc(x):
    m=re.match(r'(\d\d-\d{4})(?:\.(\d\d))?',str(x).strip());return (m[1],m[2] or '00') if m else (None,None)
def ti(t):
    t=re.sub(r'\s*[\(\[#].*$','',str(t)).strip(' -.,="');t=re.sub(r'\s+',' ',t);return t.title().replace('Ii','II').replace('IIi','III').replace(' Iv',' IV') if t.isupper() or t.islower() else t
# buckets
new=lambda:dict(c=0,d=0,w=0,pw=[],l=0,lw=[],t=C.Counter())
A=C.defaultdict(new);LV=C.defaultdict(C.Counter);TW=C.defaultdict(list)
def keys(s,x): return [s]+([s+'.'+x] if x!='00' else [])
h,p=T('perm');bad=0;noloc=0
days=sorted(d for r in p if re.match(r'20\d\d-\d\d',d:=str(r[h['DECISION_DATE']])[:10]))
span=[days[len(days)//2000],days[-1]]
for r in p:
    s,x=soc(r[h['PWD_SOC_CODE']])
    if not s:bad+=1;continue
    z,c,f=loc(r[h['PRIMARY_WORKSITE_POSTAL_CODE']],r[h['PRIMARY_WORKSITE_COUNTY']],r[h['PRIMARY_WORKSITE_STATE']])
    if not c:noloc+=1
    q=r[h['CASE_STATUS']];k='c' if q.startswith('Cert') else 'd' if q=='Denied' else 'w'
    w=ann(r[h['JOB_OPP_WAGE_FROM']],r[h['JOB_OPP_WAGE_PER']]) if k=='c' else None;t=ti(r[h['JOB_TITLE']])
    for s1 in keys(s,x):
        for g in ['US']+(['s'+f] if f else [])+(['c'+c] if c else [])+(['z'+z] if z else []):
            a=A[s1,g];a[k]+=1;a['t'][t.lower()]+=1
            if w:a['pw'].append(w)
        if w:TW[s1,t.lower()].append(w)
        TW[s1,'~'+t.lower()].append(t)
h,p=T('lca');noloc=0
for r in p:
    if not r[h['CASE_STATUS']].startswith('Certified'):continue
    s,x=soc(r[h['SOC_CODE']])
    if not s:continue
    z,c,f=loc(r[h['WORKSITE_POSTAL_CODE']],r[h['WORKSITE_COUNTY']],r[h['WORKSITE_STATE']])
    if not c:noloc+=1
    w=ann(r[h['WAGE_RATE_OF_PAY_FROM']],r[h['WAGE_UNIT_OF_PAY']])
    for s1 in keys(s,x):
        for g in ['US']+(['s'+f] if f else [])+(['c'+c] if c else [])+(['z'+z] if z else []):
            a=A[s1,g];a['l']+=1
            if w:a['lw'].append(w)
# skills
SK={}
for n in '''Python|Java|JavaScript|TypeScript|C#|C++|SQL|HTML|CSS|React|Angular|Node.js|Spring|Kotlin|Swift|Ruby|PHP|Scala|Perl|MATLAB|SAS|SPSS|Stata|Linux|Unix|Docker|Kubernetes|Terraform|Jenkins|Git|Kafka|Spark|Hadoop|Hive|Snowflake|Databricks|Airflow|Oracle|PostgreSQL|MySQL|MongoDB|Cassandra|Redis|Tableau|Power BI|Looker|Excel|VBA|PowerPoint|Salesforce|ServiceNow|Workday|SAP|NetSuite|QuickBooks|PeopleSoft|Informatica|SSIS|SSRS|Jira|Selenium|TensorFlow|PyTorch|Pandas|Splunk|Agile|Scrum|DevOps|CI/CD|REST|GraphQL|Microservices|ETL|AutoCAD|Revit|SolidWorks|CATIA|ANSYS|Simulink|LabVIEW|Verilog|VHDL|Cadence|Synopsys|PLC|Six Sigma|Lean|GAAP|IFRS|Bloomberg|HIPAA|GMP|HPLC|Epic|CNC|Spanish|Mandarin|Korean|Japanese|Primavera|Procore|Bluebeam|GIS|ArcGIS|Figma|Photoshop|Android|iOS|.NET|Azure DevOps|Cybersecurity|CISSP|Sarbanes-Oxley|Financial modeling|Risk management|Project management|Data modeling|Statistical modeling|Machine learning|Deep learning|Large language models|Natural language processing|Computer vision|Cloud computing|Google Cloud|Azure|AWS|Patient care|Clinical trials|Regression analysis|A/B testing|Object-oriented programming|Distributed systems|Unit testing|Forklift|Welding|Payroll|Tax returns|Auditing|Credit analysis|Underwriting|Amazon Connect'''.split('|'): SK[n]=re.escape(n)
SK.update({'AWS':r'AWS|Amazon Web Services','Google Cloud':r'GCP|Google Cloud','React':r'React(?:\.?js)?','Node.js':r'Node\.?js','Angular':r'Angular(?:\.?js)?','REST':r'REST(?:ful)?(?= ?(?:API|web|service))','Excel':r'(?:MS|Microsoft|advanced|using|in) Excel|Excel(?= \()','Spring':r'Spring ?Boot|Spring(?= (?:MVC|Framework|Cloud))','Machine learning':r'machine learning','Large language models':r'large language models?|LLMs?|generative AI','Natural language processing':r'natural language processing|NLP','CI/CD':r'CI ?/ ?CD','Lean':r'Lean(?= (?:manufacturing|Six|principles))','Epic':r'Epic(?= (?:EMR|EHR|systems))','Spark':r'(?:Apache |Py)?Spark','Hive':r'Hive','.NET':r'\.NET','Scala':r'Scala','Git':r'Git(?:Hub|Lab)?','Unit testing':r'unit test(?:s|ing)','Agile':r'Agile','Tax returns':r'tax returns?','Statistical modeling':r'statistical model(?:s|ing)','Data modeling':r'data model(?:s|ing)','Financial modeling':r'financial model(?:s|ing)','A/B testing':r'A/B test(?:s|ing)','Object-oriented programming':r'object[- ]oriented (?:programming|design)','GAAP':r'(?:U\.?S\.? )?GAAP','Sarbanes-Oxley':r'Sarbanes|SOX','Oracle':r'Oracle','PyTorch':r'PyTorch','Java':r'Java(?!Script)'})
CS={'REST','Spring','Lean','Epic','Scala','Hive','Swift','Git','SAP','PLC','GIS','GMP','ETL','SAS','Agile','Oracle','Spark','Ruby','Perl','CATIA','Excel','Redis','Bloomberg','Cadence','SQL','CSS','.NET'}
RX={n:re.compile(r'(?<![A-Za-z0-9])(?:'+r+r')(?![A-Za-z0-9+#])',0 if n in CS else re.I) for n,r in SK.items()}
EXTRA={'Professional engineer license':r'professional engineer|P\.E\. license','CPA license':r'\bCPA\b|certified public accountant','Medical license':r'medical licen[sc]e|license to practice medicine','Nursing license':r'(?:registered )?nurs(?:e|ing) licen[sc]e|RN licen[sc]e|NCLEX','Board certified or eligible':r'board[- ](?:certifi|eligib)',"Driver's license":r"driver.?s.? licen[sc]e",'Teaching certificate':r'teach(?:ing|er).{0,12}(?:certif|licen)','Background check':r'background check','Travel':r'travel (?:required|to|up)','Telecommuting allowed':r'telecommut|remote work|work from home'}
RX.update({n:re.compile(r,re.I) for n,r in EXTRA.items()})
ED={'None':0,'High School/GED':1,"Associate's":2,"Bachelor's":3,"Master's":4,'Doctorate (PhD)':5,'Other degree (JD, MD, etc.)':6}
LEV={'Level I':0,'Level II':1,'Level III':2,'Level IV':3}
h,p=T('pw');R=C.defaultdict(lambda:dict(n=0,g=C.defaultdict(lambda:[0]*4),sk=C.defaultdict(list),sup=[[0]*4,[0]*4],w=[],src=C.Counter(),txt=0,skl=C.defaultdict(lambda:[0]*4)))
for r in p:
    if r[h['VISA_CLASS']]!='PERM' or r[h['CASE_STATUS']]=='Withdrawn':continue
    s,x=soc(r[h['PWD_SOC_CODE']]);
    if not s:continue
    s2,x2=soc(r[h['O_NET_CODE']])
    if s2==s and x=='00':x=x2
    w=ann(r[h['PWD_WAGE_RATE']],r[h['PWD_UNIT_OF_PAY']]);l=LEV.get(r[h['PWD_OES_WAGE_LEVEL']])
    e=ED.get(r[h['REQUIRED_EDUCATION_LEVEL']]);m=0
    if r[h['REQUIRED_EXPERIENCE']]=='Y':
        try:m=float(r[h['REQUIRED_EXPERIENCE_MONTHS']])
        except:m=None
    b=None if m is None else 0 if m==0 else 1 if m<=12 else 2 if m<=24 else 3 if m<=36 else 4 if m<=48 else 5 if m<=60 else 6
    tx=str(r[h['SPEC_REQ_OTHER']])+' '+str(r[h['SPEC_REQ_LICENSE_CERT']]);has=len(tx)>12
    f=[n for n,q in RX.items() if q.search(tx)] if has else []
    for s1 in keys(s,x):
        a=R[s1];a['n']+=1;a['src'][r[h['PWD_WAGE_SOURCE']]]+=1;a['txt']+=has
        if w:a['w'].append(w)
        if l is not None:
            if e is not None and b is not None:a['g'][e,b][l]+=1
            a['sup'][r[h['SUPERVISE_OTHER_EMP']]=='Y'][l]+=1
        for n in f:
            if w:a['sk'][n].append(w)
            if l is not None:a['skl'][n][l]+=1
# wages
xw=C.defaultdict(set)
for r in csv.DictReader(open(WD+'xwalk_plus.csv',encoding='latin1')): xw[r['TruncOnetCode']].add(r['OES_SOCCODE'])
geo={};an={}
for r in csv.DictReader(open(WD+'Geography.csv',encoding='latin1')):
    sf=AB.get(r['StateAb']);
    if not sf:continue
    n=r['CountyTownName'];c=CN.get((sf,re.sub(r'[^A-Z]','',n.upper()))) or CN.get((sf,nz(n)))
    if c:geo[c]=r['Area'];an[r['Area']]=r['AreaName']
al=sorted(an);ai={a:i for i,a in enumerate(al)}
W=C.defaultdict(lambda:[0]*len(al));lab=C.Counter()
for r in csv.DictReader(open(WD+'ALC_Export.csv',encoding='latin1')):
    if r['Area'] not in ai:continue
    lv=[r['Level%d'%i] for i in(1,2,3,4)]
    if not all(lv):lab[r['Label']]+=1;continue
    y=r['Label']=='Annual Wage' or float(lv[0])>2000
    W[r['SocCode']][ai[r['Area']]]=[(round(float(v)) if y else round(float(v)*2080)) for v in lv]+[int(r['GeoLvl'])]
core=load('jobs.json');J={j[0] for j in core};J6={c[:7] for c in J}
old={r[0]:r[2] for f in glob.glob(S+'w??.json') for r in json.load(open(f))};oa=[a[0] for a in load('areas.json')] if os.path.exists(S+'areas.json') else []
wf=C.defaultdict(list);nw=[]
for s in sorted(J6):
    k=s if s in W else next((o for o in xw.get(s,()) if o in W),None)
    if k:wf[s[:2]].append([s,k if k!=s else 0,W[k]])
    else:nw.append(s)
for f in glob.glob(S+'w??.json'):os.remove(f)
for f,x in wf.items():dump(f'w{f}.json',x)
dump('areas.json',[[a,an[a]] for a in al]);dump('ctyarea.json',[[c,ai[a]] for c,a in sorted(geo.items())])
# filings out
def nice(s,t):
    a=TW.get((s,'~'+t));return C.Counter(a).most_common(1)[0][0] if a else t
def row(a,full):
    r=[a['c'],a['d'],a['w'],med(a['pw']),a['l'],med(a['lw'])]
    return r+[med(a['pw'],.25),med(a['pw'],.75)] if full else r
G=C.defaultdict(lambda:[None,[],[],[]])
for (s,g),a in A.items():
    if s[:7] not in J6:continue
    if g=='US':G[s][0]=row(a,1)+[[[nice(s,t),n,med(TW.get((s,t),[]))] for t,n in a['t'].most_common(12) if n>=3]]
    elif g[0]=='s':G[s][1].append([g[1:]]+row(a,1))
    elif g[0]=='c':G[s][2].append([g[1:]]+row(a,1)+([[[nice(s,t),n] for t,n in a['t'].most_common(3) if n>=2]] if a['c']+a['d']+a['w']>=5 else []))
    else:G[s][3].append([g[1:]]+row(a,0))
for f in glob.glob(S+'p*.json'):
    if os.path.basename(f) not in('places.json',):os.remove(f)
fam=C.defaultdict(list);idx=[];big=0
for s in sorted(set(G)|{k for k in R if k[:7] in J6}):
    g=G[s];q=R.get(s)
    if len(s)>7 and (g[0] is None or sum(g[0][:3])<20) :continue
    if g[0] is None and not q:continue
    qo=None
    if q:
        n=q['txt'] or 1
        sk=sorted(((k,len(v),med(v),q['skl'][k]) for k,v in q['sk'].items() if len(v)>=max(10,.02*n)),key=lambda t:-t[1])[:24]
        qo=[q['n'],med(q['w']),q['txt'],[[e,b]+v for (e,b),v in sorted(q['g'].items()) if sum(v)>=5],[list(x) for x in sk],q['sup']]
    rec=[s,g[0],sorted(g[1]),sorted(g[2]),sorted(g[3]),qo]
    if len(g[3])>1500:dump(f'p{s.replace("-","").replace(".","_")}.json',[rec]);big+=1;idx.append(s)
    else:fam[s[:2]].append(rec);idx.append(s+'*')
for f,x in fam.items():dump(f'p{f}.json',x)
dump('pidx.json',idx)
# The rule of February 9, 2027 lifts every wage level. Level I jumping by a tenth or more
# from one file to the next marks the switch; a normal yearly update is far smaller.
now={r[0]:r[2] for x in wf.values() for r in x};pos={a:i for i,a in enumerate(oa)};ratio=[]
for k,row in now.items():
    for i,a in enumerate(al):
        if k in old and a in pos and row[i] and old[k][pos[a]]:ratio.append(row[i][0]/old[k][pos[a]][0])
v=load('vintage.json')[0];basis=v.get('wageBasis','old');change=statistics.median(ratio) if ratio else 1
if change>=1.1 and datetime.date.today()>=datetime.date(2027,1,1):basis='new'
y=int(re.search(r'OFLC_Wages_(\d{4})',json.load(open(WORK+'/found.json'))['wages']['url'])[1])
vintage(filings=[span[0][:7],span[1][:7]],wages=y,wageBasis=basis)
print('filings',span,'wage year',y,basis,f'level I change {change:.3f}','big files',big,'records',len(idx))
