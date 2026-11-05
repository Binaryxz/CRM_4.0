# Cleanup agreed with the owner on 05/11/2026:
#   companies: merge same-HubSpot-ID duplicates; delete companies with no contact and no deal,
#              except the "<number>.com" ones and "Sem nome" (kept on purpose)
#   deals:     same-HubSpot-ID duplicates (the CRM cannot merge deals): their Chatwoot conversations
#              move to the kept deal, then the extra deal goes to the trash
#   people:    merge duplicates (same phone + first name, or same real e-mail, see dedupe.py);
#              delete contacts with no phone and no e-mail that are not a deal's main contact
# Merges use the CRM's native merge through the API key, so the reverse mirror ignores them.
# usage: cleanup.py preview|dryrun|apply
import sys,os,json,time,collections
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from neon import sql
from gql import gql
from dedupe import groups_people,keep_first,S
def by_hs(table,col):
    rows=sql(f'''select id,"{col}" hs,"updatedAt" u from {S}.{table} where "deletedAt" is null and "{col}" in
                 (select "{col}" from {S}.{table} where "deletedAt" is null and "{col}" is not null group by 1 having count(*)>1)''')['rows']
    g=collections.defaultdict(list)
    for r in rows: g[r['hs']].append(r)
    return list(g.values())
EMPTY_CO=f'''select id from {S}.company co where co."deletedAt" is null and name !~ '^[0-9]+[.]com$' and name<>'Sem nome'
  and not exists(select 1 from {S}.person p where p."companyId"=co.id and p."deletedAt" is null)
  and not exists(select 1 from {S}.opportunity o where o."companyId"=co.id and o."deletedAt" is null)'''
EMPTY_P=f'''select id from {S}.person p where p."deletedAt" is null and coalesce(p."phonesPrimaryPhoneNumber",'')='' and coalesce(p."emailsPrimaryEmail",'')=''
  and not exists(select 1 from {S}.opportunity o where o."pointOfContactId"=p.id and o."deletedAt" is null)'''
MERGES=[('Companies','empresas duplicadas',lambda:by_hs('company','hubspotCompanyId')),
        ('People','contatos duplicados',groups_people)]
DELETES=[('Companies','empresas sem contato nem negocio',EMPTY_CO),('People','contatos sem telefone e sem e-mail',EMPTY_P)]
def merge(plural,ids,dry):
    return gql(f'mutation($ids:[UUID!]!,$d:Boolean){{merge{plural}(ids:$ids,conflictPriorityIndex:0,dryRun:$d){{id}}}}',{'ids':ids,'d':dry},'graphql')
if __name__=='__main__':
    mode=sys.argv[1]; log=open(f'{D}/../dados/limpeza_{time.strftime("%Y%m%d_%H%M")}_{mode}.jsonl','a')
    for plural,label,fn in MERGES:
        gs=[[r['id'] for r in keep_first(v)][:9] for v in fn()]
        print(f'{label}: {len(gs)} grupos, {sum(len(g)-1 for g in gs)} registros a remover',flush=True)
        if mode=='preview': continue
        done=fail=0
        for g in (gs[:1] if mode=='dryrun' else gs):
            r=merge(plural,g,mode=='dryrun'); ok=not r.get('errors')
            log.write(json.dumps({'op':'merge','obj':plural,'keep':g[0],'removed':g[1:],'ok':ok,'err':r.get('errors')})+'\n')
            done+=ok; fail+=not ok
            if mode=='dryrun': print('  dryrun',plural,'ok' if ok else r.get('errors'))
            if (done+fail)%100==0: print(' ',time.strftime('%H:%M:%S'),done,'ok',fail,'falhas',flush=True)
        print(f'  {label}: {done} ok, {fail} falhas',flush=True)
    gs=[[r['id'] for r in keep_first(v)] for v in by_hs('opportunity','hubspotDealId')]
    print(f'negocios duplicados: {len(gs)} grupos, {sum(len(g)-1 for g in gs)} a remover',flush=True)
    if mode=='apply':
        for g in gs:
            rm=",".join(f"'{x}'" for x in g[1:])
            sql(f'''update {S}."_conversaChatwoot" set "negocioId"='{g[0]}' where "negocioId" in ({rm})''')
            r=gql('mutation($ids:[UUID!]!){deleteOpportunities(filter:{id:{in:$ids}}){id}}',{'ids':g[1:]},'graphql')
            log.write(json.dumps({'op':'dedupe_deal','keep':g[0],'removed':g[1:],'ok':not r.get('errors'),'err':r.get('errors')})+'\n')
            if r.get('errors'): print('  erro',r['errors'][:1])
        print('  negocios duplicados: feito',flush=True)
    for plural,label,q in DELETES:
        ids=[r['id'] for r in sql(q)['rows']]
        print(f'{label}: {len(ids)} a apagar (vao para a lixeira)',flush=True)
        if mode!='apply': continue
        for i in range(0,len(ids),50):
            b=ids[i:i+50]
            r=gql(f'mutation($ids:[UUID!]!){{delete{plural}(filter:{{id:{{in:$ids}}}}){{id}}}}',{'ids':b},'graphql')
            log.write(json.dumps({'op':'delete','obj':plural,'ids':b,'ok':not r.get('errors'),'err':r.get('errors')})+'\n')
            if r.get('errors'): print('  erro',r['errors'][:1])
        print(f'  {label}: apagados',flush=True)
