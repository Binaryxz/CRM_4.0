# Finds duplicates with conservative rules and merges them with the CRM's native merge
# (tasks, notes, conversations and deals move to the kept record).
#   people:  same normalized phone AND same first name, or same real e-mail
#   deals:   same main contact + same pipeline, both open
#   companies: same real website domain
# The kept record is the one linked to HubSpot, then the most recently updated.
# usage: dedupe.py preview|apply [people|deals|companies]
import json,sys,os,re,collections,time
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from neon import sql
from ugql import ugql
S='workspace_3opw4hkf9s48qnyr2iw2ib9wa'
def digits(p): return re.sub(r'\D','',p or '')
def groups_people():
    rows=sql(f'''select id,lower(coalesce("nameFirstName",'')) fn,"phonesPrimaryPhoneCallingCode" cc,"phonesPrimaryPhoneNumber" n,lower(coalesce("emailsPrimaryEmail",'')) e,
                 "hubspotContactId" hs,"updatedAt" u from {S}.person where "deletedAt" is null''')['rows']
    uf={r['id']:r['id'] for r in rows}
    def find(x):
        while uf[x]!=x: uf[x]=uf[uf[x]]; x=uf[x]
        return x
    def union(a,b): uf[find(a)]=find(b)
    by=collections.defaultdict(list)
    for r in rows:
        d=digits(r['n'])
        if len(d)>=8 and r['fn']: by[('p',d[-9:],r['fn'])].append(r['id'])
        if r['e'] and not re.match(r'sem\.registro@',r['e']): by[('e',r['e'])].append(r['id'])
    for ids in by.values():
        for x in ids[1:]: union(ids[0],x)
    g=collections.defaultdict(list)
    for r in rows: g[find(r['id'])].append(r)
    return [v for v in g.values() if len(v)>1]
def groups_deals():
    rows=sql(f'''select id,"pointOfContactId" p,pipeline,stage,"hubspotDealId" hs,"updatedAt" u from {S}.opportunity where "deletedAt" is null and "pointOfContactId" is not null
                 and stage not in ('NEGOCIO_PERDIDO','NEGOCIO_FECHADO','ACCOUNT_MANAGEMENT')''')['rows']
    g=collections.defaultdict(list)
    for r in rows: g[(r['p'],r['pipeline'])].append(r)
    return [v for v in g.values() if len(v)>1]
def groups_companies():
    rows=sql(f'''select id,lower(regexp_replace(coalesce("domainNamePrimaryLinkUrl",''),'^https?://(www\\.)?','')) d,"hubspotCompanyId" hs,"updatedAt" u from {S}.company where "deletedAt" is null''')['rows']
    g=collections.defaultdict(list)
    for r in rows:
        if r['d'] and not re.match(r'^\d+\.com$',r['d']): g[r['d'].rstrip('/')].append(r)
    return [v for v in g.values() if len(v)>1]
def keep_first(v): return sorted(v,key=lambda r:(not r.get('hs'),-(time.mktime(time.strptime(str(r['u'])[:19],'%Y-%m-%d %H:%M:%S')) if r.get('u') else 0)))
KIND={'people':('People',groups_people),'deals':('Opportunities',groups_deals),'companies':('Companies',groups_companies)}
if __name__=='__main__':
    mode=sys.argv[1]; kinds=sys.argv[2:] or list(KIND)
    for k in kinds:
        plural,fn=KIND[k]; gs=fn()
        print(f'{k}: {len(gs)} grupos | {sum(len(v)-1 for v in gs)} registros a mesclar | maior grupo {max((len(v) for v in gs),default=0)}')
        json.dump([[r['id'] for r in keep_first(v)] for v in gs],open(f'{D}/dedupe_{k}.json','w'))
        if mode!='apply': continue
        done=fail=0
        for v in gs:
            ids=[r['id'] for r in keep_first(v)][:9]
            r=ugql(f'mutation($ids:[UUID!]!){{merge{plural}(ids:$ids,conflictPriorityIndex:0,dryRun:false){{id}}}}',{'ids':ids})
            if r.get('errors'): fail+=1
            else: done+=1
            if (done+fail)%100==0: print(time.strftime('%H:%M:%S'),k,done,'mesclados',fail,'falhas',flush=True)
        print(k,'mesclados',done,'| falhas',fail)
