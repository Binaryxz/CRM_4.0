# Deletes COMPLETED jobs (history only) of the given queues through the CRM admin panel.
import sys; sys.path.insert(0,'.'); from ugql import ugql
for q in sys.argv[1:]:
    total=0
    while True:
        r=ugql('query($q:String!){getQueueJobs(queueName:$q,state:COMPLETED,limit:50){jobs{id}}}',{'q':q},ep='admin-panel')
        if not (r.get('data') or {}).get('getQueueJobs'): print(q,'consulta falhou',str(r)[:150]); break
        ids=[j['id'] for j in r['data']['getQueueJobs']['jobs']]
        if not ids: break
        d=ugql('mutation($q:String!,$ids:[String!]!){deleteJobs(queueName:$q,jobIds:$ids){deletedCount}}',{'q':q,'ids':ids},ep='admin-panel')
        if d.get('errors'): print(q,'erro',d['errors'][0]['message'][:150]); break
        total+=d['data']['deleteJobs']['deletedCount'] if isinstance(d['data']['deleteJobs'],dict) else len(ids)
        if total>5000: break
    print(q,'concluídas apagadas:',total)
