# Runs the v3 stage review (etapa_v3.py) on a given deal list only, writing facts to a separate file.
# Used on 28/11/2026 to update the CRM from newsales / NewSales-desativada / NewSales3 / NovoSales
# without the "new" inbox (owner's decision). usage: etapa_v3_escopo.py facts|preview|apply <escopo.json> <fatos.jsonl>
import sys,os,json
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
import etapa_v3 as V
cmd,scope_file,out=sys.argv[1],sys.argv[2],sys.argv[3]
SCOPE=set(json.load(open(scope_file))); V.OUT=out
CAIXAS=['newsales','NewSales-desativada','NewSales3','NovoSales']
_orig=V.convs_by_deal
def scoped(caixas=None):
    return {d:cs for d,cs in _orig(CAIXAS).items() if d in SCOPE}
V.convs_by_deal=scoped
sys.argv=[sys.argv[0],cmd]+CAIXAS
exec(compile(open(os.path.join(D,'etapa_v3.py')).read().split("if __name__=='__main__':",1)[1].replace('\n    ','\n'),'etapa_v3_main','exec'),vars(V))
