# CRM object "Agendas do Felipe": one row per person whose Google Calendar the bot follows. The person pastes the
# calendar's secret iCal address (Google Agenda > Configurações > a agenda > "Endereço secreto no formato iCal"),
# so no Google Cloud app is needed; n8n reads it every 5 min and sends Felipe to every event with a Meet link.
# usage: agendas_felipe_setup.py
import os,sys
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from codigos_anuncio_setup import add,obj  # noqa: E402
a=obj('agendaFelipe','agendasFelipe','Agenda do Felipe','Agendas do Felipe','IconCalendarUser',
      'Agendas do Google que o Felipe acompanha: ele entra em todo evento com link do Meet. Cole o endereço secreto iCal.')
add(a,'linkIcal','Endereço secreto iCal','TEXT','Google Agenda > Configurações > sua agenda > Integrar agenda > '
    '"Endereço secreto no formato iCal" (termina em basic.ics). Não compartilhe.','IconLink')
add(a,'ativo','Ativo','BOOLEAN','Desligue para o Felipe parar de entrar nas reuniões desta agenda','IconToggleRight',{'defaultValue':True})
print('ok')
