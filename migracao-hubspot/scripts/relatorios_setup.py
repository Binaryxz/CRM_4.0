# Creates the CRM object "Relatórios": one row per report the routines produce (daily no-reply PDF, code
# ranking, weekly campaigns and creatives), with the file attached (aba Files) and a short summary.
# usage: relatorios_setup.py
import json,os,sys
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from codigos_anuncio_setup import add,obj  # noqa: E402  (also makes sure the ranking objects exist)

TIPOS=[('SEM_RESPOSTA','Clientes sem resposta','red'),('RANKING','Ranking de códigos','purple'),
       ('CAMPANHAS','Campanhas','blue'),('CRIATIVOS','Criativos','green')]
r=obj('relatorio','relatorios','Relatório','Relatórios','IconReportAnalytics',
      'Relatórios gerados pelas rotinas (arquivo na aba Files). Um por dia/tipo; a rotina substitui o do mesmo dia.')
add(r,'tipo','Tipo','SELECT','Qual rotina gerou','IconTag',
    {'options':[{'value':v,'label':l,'color':c,'position':i} for i,(v,l,c) in enumerate(TIPOS)]})
add(r,'data','Data','DATE','Dia do relatório','IconCalendar')
add(r,'resumo','Resumo','TEXT','Principais números (o completo está no arquivo anexado)','IconFileText')
add(r,'arquivo','Arquivo','TEXT','Nome do arquivo anexado','IconPaperclip')
print('ok')
