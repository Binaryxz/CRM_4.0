# Campaign code extraction from the lead's first WhatsApp message. Ads prefill
# "Olá! Tenho interesse e queria mais informações[ do <produto>][, por favor][.!] <CÓDIGO>"
# and the code after the template identifies the campaign. Known formats (11/2026):
#   02api emp | 01api fin   [F2.T.5] | [F5.T4n]   n#1 | q#F | f#   5fprpeemp | 5feint
import re
TEMPLATE=re.compile(r'tenho interesse e queria mais informa[cç](?:õ|o)es'
                    r'(?:\s*d[oa]s?\s+(?P<prod>tech operations lite|tech operations|fintech ?os|digital employees|banking|acheumdev))?'
                    r'\s*[,.!]?\s*(?:por favor)?\s*[,.!]?\s*(?P<rest>.*)$',re.I|re.S)
CODE=re.compile(r'^(?:\[[\w.]{2,15}\]|\d{2}api ?[a-z]{2,8}|[a-z]{1,3}#[\w]{0,4}|\d[a-z]{3,12}|\d)$',re.I)
PROD={'tech operations lite':'Tech Operations Lite','tech operations':'Tech Operations','fintech os':'Fintech OS','fintechos':'Fintech OS','digital employees':'Digital Employees'}
def extrair(texto):
    """returns (campanha, produto, veio_de_anuncio)"""
    t=re.sub(r'\s+',' ',texto or '').strip()
    m=TEMPLATE.search(t)
    if not m: return None,None,False
    prod=PROD.get((m.group('prod') or '').lower())
    rest=m.group('rest').strip().strip('.,!').strip()
    code=None
    if rest and CODE.match(rest): code=rest.lower() if not rest.startswith('[') else rest.upper()
    elif rest:
        b=re.search(r'(\[[\w.]{2,15}\])',rest)
        if b: code=b.group(1).upper()
    return code,prod,True
if __name__=='__main__':
    for t in ['Olá! Tenho interesse e queria mais informações. 02api emp','Olá! Tenho interesse e queria mais informações do Tech Operations [F2.T.5]',
              'Olá! Tenho interesse e queria mais informações, por favor. n#1','Olá! Tenho interesse e queria mais informações, por favor.f#',
              'Olá! Tenho interesse e queria mais informações do Tech Operations[F5.T4n]','Olá! Tenho interesse e queria mais informações, por favor. 5fprpeemp',
              'Olá! Tenho interesse e queria mais informações do Fintech Os, por favor!ok','Bom dia','Olá! Tenho interesse e queria mais informações do Tech Operations, por favor!']:
        print(extrair(t),'<-',t[-45:])
