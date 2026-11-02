# Workflows do HubSpot (inventário para recriar na Vendas Soberana)
Gerado automaticamente a partir da API do HubSpot.

## 🟢 Comunicação - Teste SMS  (id 1638971011, objeto: Contato)
- **Entra quando:** MANUAL
- Ação de app externo

## 🟢 Comunicação - Teste SMS 1 hora antes da reunião  (clonado)  (id 1641301354, objeto: Contato)
- **Entra quando:** hs_meeting_start_time IS_BETWEEN None
- Enviar e-mail interno/notificação
- Ação de app externo
- Ramificação
- Atualizar campo: link_da_reuniao = {"staticValue": "{{ fetched_objects.fetched_object_136868793.hs_meeting_body }}"
- Esperar 1441 MINUTES
- Esperar 4320 MINUTES

## 🟢 Comunicação - Teste SMS 2  (id 1639275905, objeto: Contato)
- **Entra quando:** EVENT_BASED
- Esperar 1 MINUTES
- Ramificação/condição

## 🟢 Comunicação - Teste envio de SMS  (id 1639296538, objeto: Contato)
- **Entra quando:** MANUAL
- Ação de app externo

## 🟢 Enviar um e-mail de acompanhamento após o envio do formulário  (id 1691027576, objeto: Contato)
- **Entra quando:** None  None
- Criar registro

## 🟢 Enviar um e-mail de acompanhamento após o envio do formulário  (id 1691810433, objeto: Contato)
- **Entra quando:** None  None
- Criar registro

## 🟢 O pipeline é "Pipeline Irlanda - Inbound", a fase é "Agendar Reunião"  (id 1691015353, objeto: Negócio)
- **Entra quando:** pipeline IS_ANY_OF ['793497878']; dealstage IS_ANY_OF ['1162283266']
- Criar tarefa: "[Agendar reunião] Agendar reunião comercial"

## 🟢 O pipeline é "Pipeline Irlanda - Inbound", a fase é "Alteração do Escopo"  (id 1691010180, objeto: Negócio)
- **Entra quando:** pipeline IS_ANY_OF ['793497878']; dealstage IS_ANY_OF ['1162300208']
- Criar tarefa: "[Altareação de escopo] Elabore a proposta adaptada"

## 🟢 O pipeline é "Pipeline Irlanda - Inbound", a fase é "Apresentação"  (id 1691008622, objeto: Negócio)
- **Entra quando:** pipeline IS_ANY_OF ['793497878']; dealstage IS_ANY_OF ['1162283267']
- Criar tarefa: "[Apresentação] Avaliar lead antes da apresentação"

## 🟢 O pipeline é "Pipeline Irlanda - Inbound", a fase é "Conexão"  (id 1691008618, objeto: Negócio)
- **Entra quando:** pipeline IS_ANY_OF ['793497878']; dealstage IS_ANY_OF ['1162283264']
- Criar tarefa: "[Conexão] Agendar reunião "

## 🟢 O pipeline é "Pipeline Irlanda - Inbound", a fase é "Contrato"  (id 1691015426, objeto: Negócio)
- **Entra quando:** pipeline IS_ANY_OF ['793497878']; dealstage IS_ANY_OF ['1162300211']
- Criar tarefa: "Enviar e-mail para análise de crédito e subir contrato"

## 🟢 O pipeline é "Pipeline Irlanda - Inbound", a fase é "Definindo Escopo"  (id 1691015424, objeto: Negócio)
- **Entra quando:** pipeline IS_ANY_OF ['793497878']; dealstage IS_ANY_OF ['1162300206']
- Criar tarefa: "[Definindo escopo] FUP após envio da proposta"

## 🟢 O pipeline é "Pipeline Irlanda - Inbound", a fase é "Lead"  (id 1690990463, objeto: Negócio)
- **Entra quando:** pipeline IS_ANY_OF ['793497878']; dealstage IS_ANY_OF ['1162283193']
- Criar tarefa: "[Lead] Dia 1 - Realizar primeiro contato [24 Horas]"

## 🟢 O pipeline é "Pipeline Irlanda - Inbound", a fase é "Mapeamento"  (id 1691010172, objeto: Negócio)
- **Entra quando:** pipeline IS_ANY_OF ['793497878']; dealstage IS_ANY_OF ['1162283265']
- Criar tarefa: "[Mapeamento] FUP "

## 🟢 O pipeline é "Pipeline Irlanda - Inbound", a fase é "Negociação"  (id 1690990470, objeto: Negócio)
- **Entra quando:** pipeline IS_ANY_OF ['793497878']; dealstage IS_ANY_OF ['1162300209']
- Criar tarefa: "[Negociação] FUP da negociação"

## 🟢 O pipeline é "Pipeline Irlanda - Inbound", a fase é "Pré-proposta Enviada"  (id 1691034530, objeto: Negócio)
- **Entra quando:** pipeline IS_ANY_OF ['793497878']; dealstage IS_ANY_OF ['1162300207']
- Criar tarefa: "[Pré-prosposta] FUP após envio da pré-proposta"

## 🟢 O pipeline é "Pipeline Irlanda - Inbound", a fase é "Target Outbound"  (id 1690990462, objeto: Negócio)
- **Entra quando:** pipeline IS_ANY_OF ['793497878']; dealstage IS_ANY_OF ['1162283191']
- Criar tarefa: "[Target Outbound] Realizar contato"

## 🟢 O pipeline é "Pipeline de vendas", a fase do negócio é "Apresentação"  (id 1607886599, objeto: Negócio)
- **Entra quando:** pipeline IS_ANY_OF ['default']; dealstage IS_ANY_OF ['950416988']
- Criar tarefa: "[Apresentação] Avaliar lead antes da apresentação"

## 🟢 O pipeline é "Pipeline de vendas", a fase do negócio é "Contrato"  (id 1629728103, objeto: Negócio)
- **Entra quando:** pipeline IS_ANY_OF ['default']; dealstage IS_ANY_OF ['950309210']
- Criar tarefa: "Enviar e-mail para análise de crédito e subir contrato"

## 🟢 O pipeline é "Pipeline de vendas", a fase do negócio é "Definindo escopo"  (id 1607886644, objeto: Negócio)
- **Entra quando:** pipeline IS_ANY_OF ['default']; dealstage IS_ANY_OF ['950416989']
- Criar tarefa: "[Definindo escopo] FUP após envio da proposta"

## 🟢 O pipeline é "Pipeline de vendas", a fase do negócio é "Elaboração de proposta"  (id 1607868559, objeto: Negócio)
- **Entra quando:** pipeline IS_ANY_OF ['default']; dealstage IS_ANY_OF ['950416991']
- Criar tarefa: "[Altareação de escopo] Elabore a proposta adaptada"

## 🟢 O pipeline é "Pipeline de vendas", a fase do negócio é "Lead"  (id 1607446427, objeto: Negócio)
- **Entra quando:** pipeline IS_ANY_OF ['default']; dealstage IS_ANY_OF ['qualifiedtobuy']
- Criar tarefa: "[Lead] Dia 1 - Realizar primeiro contato [24 Horas]"

## 🟢 O pipeline é "Pipeline de vendas", a fase do negócio é "Negociação"  (id 1607862445, objeto: Negócio)
- **Entra quando:** pipeline IS_ANY_OF ['default']; dealstage IS_ANY_OF ['950464789']
- Criar tarefa: "[Negociação] FUP da negociação"

## 🟢 O pipeline é "Pipeline de vendas", a fase do negócio é "Pré-proposta enviada"  (id 1607864954, objeto: Negócio)
- **Entra quando:** pipeline IS_ANY_OF ['default']; dealstage IS_ANY_OF ['950416990']
- Criar tarefa: "[Pré-prosposta] FUP após envio da pré-proposta"

## 🟢 O pipeline é "Pipeline de vendas", a fase do negócio é "Relacionamento"  (id 1629728102, objeto: Negócio)
- **Entra quando:** pipeline IS_ANY_OF ['default']; dealstage IS_ANY_OF ['950309209']

## 🟢 O pipeline é "Pipeline de vendas", a fase do negócio é "Target Outbound"  (id 1607887148, objeto: Negócio)
- **Entra quando:** pipeline IS_ANY_OF ['default']; dealstage IS_ANY_OF ['appointmentscheduled']
- Criar tarefa: "[Target Outbound] Realizar contato"

## 🟢 Oficial - Lead para MQL  (id 1668638015, objeto: Negócio)
- **Entra quando:** dealstage IS_ANY_OF ['qualifiedtobuy']; createdate IS_AFTER None
- Atualizar campo: dealstage = {"staticValue": "1010563861", "type": "STATIC_VALUE"}

## 🟢 Operacional - Etapa Agendar reunião - Tarefa obrigatória + FUP 6 dias + Mover para Inativo  (id 1631814680, objeto: Negócio)
- **Entra quando:** pipeline IS_ANY_OF ['default']; dealstage IS_ANY_OF ['contractsent']
- Esperar 1440 MINUTES
- Criar tarefa: "[Agendar reunião] FUP D+1 - Manhã"
- Esperar 0 DAYS
- Criar tarefa: "[Agendar reunião] FUP D+1 - Tarde"
- Esperar 1440 MINUTES
- Criar tarefa: "[Agendar reunião] FUP D+2 - Manhã"
- Esperar 0 DAYS
- Criar tarefa: "[Agendar reunião] FUP D+2 - Tarde"
- Esperar 1440 MINUTES
- Criar tarefa: "[Agendar reunião] FUP D+3 - Manhã"
- Esperar 0 DAYS
- Criar tarefa: "[Agendar reunião] FUP D+3 - Tarde"
- Esperar 1440 MINUTES
- Criar tarefa: "[Agendar reunião] FUP D+4 - Manhã"
- Esperar 0 DAYS
- Criar tarefa: "[Agendar reunião] FUP D+4 - Tarde"
- Esperar 1440 MINUTES
- Criar tarefa: "[Agendar reunião] FUP D+5 - Manhã"
- Esperar 0 DAYS
- Criar tarefa: "[Agendar reunião] FUP D+5 - Tarde"
- Esperar 1440 MINUTES
- Criar tarefa: "[Agendar reunião] FUP D+6 - Manhã"
- Esperar 0 DAYS
- Criar tarefa: "[Agendar reunião] FUP D+6 - Tarde"
- Esperar 0 DAYS
- Atualizar campo: dealstage = {"staticValue": "1010563861", "type": "STATIC_VALUE"}
- Criar tarefa: "[Agendar reunião] Agendar reunião comercial"
- Atualizar campo: leads_sem_retorno = {"staticValue": "true", "type": "STATIC_VALUE"}

## 🟢 Operacional - Etapa Conexão -  Tarefa obrigatória + FUP 6 dias + Mover para Inativo  (id 1631777417, objeto: Negócio)
- **Entra quando:** pipeline IS_ANY_OF ['default']; dealstage IS_ANY_OF ['presentationscheduled']
- Criar tarefa: "[Conexão] Agendar reunião "
- Esperar 1440 MINUTES
- Criar tarefa: "[Conexão] FUP D+1 - Manhã"
- Esperar 0 DAYS
- Criar tarefa: "[Conexão] FUP D+1 - Tarde"
- Esperar 1440 MINUTES
- Criar tarefa: "[Conexão] FUP D+2 - Manhã"
- Esperar 0 DAYS
- Criar tarefa: "[Conexão] FUP D+2 - Tarde"
- Esperar 1440 MINUTES
- Criar tarefa: "[Conexão] FUP D+3 - Manhã"
- Esperar 0 DAYS
- Criar tarefa: "[Conexão] FUP D+3 - Tarde"
- Esperar 1440 MINUTES
- Criar tarefa: "[Conexão] FUP D+4 - Manhã"
- Esperar 0 DAYS
- Criar tarefa: "[Conexão] FUP D+4 - Tarde"
- Esperar 1440 MINUTES
- Criar tarefa: "[Conexão] FUP D+5 - Manhã"
- Esperar 0 DAYS
- Criar tarefa: "[Conexão] FUP D+5 - Tarde"
- Esperar 1440 MINUTES
- Criar tarefa: "[Conexão] FUP D+6 - Manhã"
- Esperar 0 DAYS
- Criar tarefa: "[Conexão] FUP D+6 - Tarde"
- Esperar 0 DAYS
- Atualizar campo: dealstage = {"staticValue": "1010563861", "type": "STATIC_VALUE"}
- Atualizar campo: leads_sem_retorno = {"staticValue": "true", "type": "STATIC_VALUE"}

## 🟢 Operacional - Etapa Mapeamento -  Etapa Conexão -  Tarefa obrigatória + FUP 6 dias + Mover para Inativo  (id 1631813888, objeto: Negócio)
- **Entra quando:** pipeline IS_ANY_OF ['default']; dealstage IS_ANY_OF ['decisionmakerboughtin']
- Esperar 1440 MINUTES
- Criar tarefa: "[Mapeamento] FUP D+1 - Manhã"
- Esperar 0 DAYS
- Criar tarefa: "[Mapeamento] FUP D+1 - Tarde"
- Esperar 1440 MINUTES
- Criar tarefa: "[Mapeamento] FUP D+2 - Manhã"
- Esperar 0 DAYS
- Criar tarefa: "[Mapeamento] FUP D+2 - Tarde"
- Esperar 1440 MINUTES
- Criar tarefa: "[Mapeamento] FUP D+3 - Manhã"
- Esperar 0 DAYS
- Criar tarefa: "[Mapeamento] FUP D+3 - Tarde"
- Esperar 1440 MINUTES
- Criar tarefa: "[Mapeamento] FUP D+4 - Manhã"
- Esperar 0 DAYS
- Criar tarefa: "[Mapeamento] FUP D+4 - Tarde"
- Esperar 1440 MINUTES
- Criar tarefa: "[Mapeamento] FUP D+5 - Manhã"
- Esperar 0 DAYS
- Criar tarefa: "[Mapeamento] FUP D+5 - Tarde"
- Esperar 1440 MINUTES
- Criar tarefa: "[Mapeamento] FUP D+6 - Manhã"
- Esperar 0 DAYS
- Criar tarefa: "[Mapeamento] FUP D+6 - Tarde"
- Esperar 0 DAYS
- Atualizar campo: dealstage = {"staticValue": "1010563861", "type": "STATIC_VALUE"}
- Criar tarefa: "[Mapeamento] FUP"
- Atualizar campo: leads_sem_retorno = {"staticValue": "true", "type": "STATIC_VALUE"}

## 🟢 Operacional - Tarefas de lembretes de leads parados a mais de 5 dias  (id 1612861303, objeto: Negócio)
- **Entra quando:** hs_v2_date_entered_appointmentscheduled IS_BEFORE None; dealstage IS_ANY_OF ['appointmentscheduled']; hs_v2_date_entered_qualifiedtobuy IS_BEFORE None; dealstage IS_ANY_OF ['qualifiedtobuy']; hs_v2_date_entered_presentationscheduled IS_BEFORE None; dealstage IS_ANY_OF ['presentationscheduled']; hs_v
- Ramificação
- Criar tarefa: "[Target Outboud] Dar andamento (parado +5 dias)"
- Criar tarefa: "[Lead] Dar andamento (parado +5 dias)"
- Criar tarefa: "[Conexão] Dar andamento (parado +5 dias)"
- Criar tarefa: "[Mapeamento] Dar andamento (parado +5 dias)"
- Criar tarefa: "[Mapeamento] Dar andamento (parado +5 dias)"
- Criar tarefa: "[Relacionamento] Dar andamento (parado +5 dias)"
- Criar tarefa: "[Contrato] Dar andamento (parado +5 dias)"

## 🟢 Operacional - Tarefas de lembretes para mais de 48 horas  (id 1612855463, objeto: Negócio)
- **Entra quando:** hs_v2_date_entered_950416989 IS_BEFORE None; dealstage IS_ANY_OF ['950416989']; hs_v2_date_entered_950416990 IS_BEFORE None; dealstage IS_ANY_OF ['950416990']; hs_v2_date_entered_950416991 IS_BEFORE None; dealstage IS_ANY_OF ['950416991']
- Ramificação
- Criar tarefa: "[Definindo escopo] Dar andamento "
- Criar tarefa: "[Pré-proposta enviada] Dar andamento "
- Criar tarefa: "[Alteração de escopo] Dar andamento "

## 🟢 Sustentação - Definir valor  temperatura (%) número  (id 1612663125, objeto: Negócio)
- **Entra quando:** temperatura____ IS_KNOWN None
- Ramificação
- Atualizar campo: temperatura_____numero = {"staticValue": "0", "type": "STATIC_VALUE"}
- Atualizar campo: temperatura_____numero = {"staticValue": "0.05", "type": "STATIC_VALUE"}
- Atualizar campo: temperatura_____numero = {"staticValue": "0.1", "type": "STATIC_VALUE"}
- Atualizar campo: temperatura_____numero = {"staticValue": "0.2", "type": "STATIC_VALUE"}
- Atualizar campo: temperatura_____numero = {"staticValue": "0.25", "type": "STATIC_VALUE"}
- Atualizar campo: temperatura_____numero = {"staticValue": "0.3", "type": "STATIC_VALUE"}
- Atualizar campo: temperatura_____numero = {"staticValue": "0.35", "type": "STATIC_VALUE"}
- Atualizar campo: temperatura_____numero = {"staticValue": "0.4", "type": "STATIC_VALUE"}
- Atualizar campo: temperatura_____numero = {"staticValue": "0.45", "type": "STATIC_VALUE"}
- Atualizar campo: temperatura_____numero = {"staticValue": "0.5", "type": "STATIC_VALUE"}
- Atualizar campo: temperatura_____numero = {"staticValue": "0.55", "type": "STATIC_VALUE"}
- Atualizar campo: temperatura_____numero = {"staticValue": "0.6", "type": "STATIC_VALUE"}
- Atualizar campo: temperatura_____numero = {"staticValue": "0.65", "type": "STATIC_VALUE"}
- Atualizar campo: temperatura_____numero = {"staticValue": "0.7", "type": "STATIC_VALUE"}
- Atualizar campo: temperatura_____numero = {"staticValue": "0.75", "type": "STATIC_VALUE"}
- Atualizar campo: temperatura_____numero = {"staticValue": "0.8", "type": "STATIC_VALUE"}
- Atualizar campo: temperatura_____numero = {"staticValue": "0.85", "type": "STATIC_VALUE"}
- Atualizar campo: temperatura_____numero = {"staticValue": "0.9", "type": "STATIC_VALUE"}
- Atualizar campo: temperatura_____numero = {"staticValue": "0.95", "type": "STATIC_VALUE"}
- Atualizar campo: temperatura_____numero = {"staticValue": "1", "type": "STATIC_VALUE"}

## 🟢 Sustentação | Definir etapa do lead (negócios)  (id 1612455002, objeto: Negócio)
- **Entra quando:** dealstage IS_KNOWN None
- Ramificação
- Atualizar campo: status_do_lead = {"staticValue": "MQL", "type": "STATIC_VALUE"}
- Atualizar campo: status_do_lead = {"staticValue": "SAL", "type": "STATIC_VALUE"}
- Atualizar campo: status_do_lead = {"staticValue": "Lead", "type": "STATIC_VALUE"}
- Atualizar campo: status_do_lead = {"staticValue": "SQL", "type": "STATIC_VALUE"}
- Atualizar campo: status_do_lead = {"staticValue": "Cliente", "type": "STATIC_VALUE"}
- Atualizar campo: status_do_lead = {"staticValue": "Negócio Perdido | Em espera", "type": "STATIC_VALUE"}

## 🟢 Sustentação | Definir etapa do lead para MQL (contatos)  (id 1612463939, objeto: Negócio)
- **Entra quando:** dealstage IS_ANY_OF ['contractsent', 'presentationscheduled', 'decisionmakerboughtin']; hs_object_id IS_KNOWN None; lifecyclestage IS_NONE_OF ['evangelist', 'salesqualifiedlead', 'customer']
- Atualizar campo: lifecyclestage = {"staticValue": "marketingqualifiedlead", "type": "STATIC_VALUE"}

## 🟢 Sustentação | Definir etapa do lead para SQL (contatos)   (id 1612463948, objeto: Negócio)
- **Entra quando:** dealstage IS_ANY_OF ['950416991', '950416990', '950309210', '950464789', '950416988', '950416989', '950309209']; hs_object_id IS_KNOWN None; lifecyclestage IS_NONE_OF ['other', 'evangelist', 'customer']
- Atualizar campo: lifecyclestage = {"staticValue": "salesqualifiedlead", "type": "STATIC_VALUE"}

## 🟢 Vendas - Disparo - Inicio do ano  (id 1757370277, objeto: Negócio)
- **Entra quando:** dealstage IS_ANY_OF ['contractsent', '950416991', '950416990', '950309210', '950309211', '950464789', '950416988', '950416989', '950309209']
- Atualizar campo: lifecyclestage = {"staticValue": "salesqualifiedlead", "type": "STATIC_VALUE"}

## 🟢 Vendas - Disparo 13.08.2026 - MQLs  (id 1865193307, objeto: Negócio)
- **Entra quando:** dealstage IS_ANY_OF ['1010563861']; createdate IS_BETWEEN None
- Atualizar campo: mql_content_1 = {"staticAppendValue": "Conteúdo 1", "type": "STATIC_APPEND_VALUE"}
- Enviar SMS (Sakari)
- Atualizar campo: dealstage = {"staticValue": "1010563861", "type": "STATIC_VALUE"}

## 🟢 Vendas - Disparo Anual   (id 1720279936, objeto: Negócio)
- **Entra quando:** dealstage IS_ANY_OF ['1010563861', 'qualifiedtobuy']; createdate IS_BEFORE None; createdate IS_BETWEEN None
- Atualizar campo: mql_content_1 = {"staticAppendValue": "Conteúdo 3", "type": "STATIC_APPEND_VALUE"}
- Enviar SMS (Sakari)
- Atualizar campo: dealstage = {"staticValue": "1010563861", "type": "STATIC_VALUE"}

## 🟢 Vendas - Disparo Lite - Tech Operations Lite  (id 1664923490, objeto: Negócio)
- **Entra quando:** dealstage IS_ANY_OF ['closedlost']; closed_lost_reason IS_ANY_OF ['Achou caro']; createdate IS_BETWEEN None
- Esperar 4320 MINUTES
- Enviar SMS (Sakari)
- Atualizar campo: nutricao_perdidos_1 = {"staticValue": "true", "type": "STATIC_VALUE"}
- Esperar 21600 MINUTES
- Atualizar campo: nutricao_perdidos_2 = {"staticValue": "true", "type": "STATIC_VALUE"}
- Ramificação
- Enviar SMS (Sakari)

## 🟢 Vendas - Disparo Mensal  (id 1718264368, objeto: Negócio)
- **Entra quando:** dealstage IS_ANY_OF ['1010563861', 'qualifiedtobuy']; createdate IS_BEFORE None; createdate IS_BETWEEN None
- Atualizar campo: mql_content_1 = {"staticAppendValue": "Conteúdo 1", "type": "STATIC_APPEND_VALUE"}
- Enviar SMS (Sakari)
- Atualizar campo: dealstage = {"staticValue": "1010563861", "type": "STATIC_VALUE"}

## 🟢 Vendas - Disparo Semestral   (id 1720279935, objeto: Negócio)
- **Entra quando:** dealstage IS_ANY_OF ['1010563861', 'qualifiedtobuy']; createdate IS_BEFORE None; createdate IS_BETWEEN None
- Atualizar campo: mql_content_1 = {"staticAppendValue": "Conteúdo 3", "type": "STATIC_APPEND_VALUE"}
- Enviar SMS (Sakari)
- Atualizar campo: dealstage = {"staticValue": "1010563861", "type": "STATIC_VALUE"}

## 🟢 Vendas - Disparo Trimestral  (id 1720279931, objeto: Negócio)
- **Entra quando:** dealstage IS_ANY_OF ['1010563861', 'qualifiedtobuy']; createdate IS_BEFORE None; createdate IS_BETWEEN None
- Atualizar campo: mql_content_1 = {"staticAppendValue": "Conteúdo 1", "type": "STATIC_APPEND_VALUE"}
- Enviar SMS (Sakari)
- Atualizar campo: dealstage = {"staticValue": "1010563861", "type": "STATIC_VALUE"}

## ⚪ Comunicação - Teste SMS 2 horas antes da reunião   (id 1639293784, objeto: Contato)
- **Entra quando:** EVENT_BASED
- Enviar e-mail interno/notificação
- Ação de app externo
- Ramificação
- Atualizar campo: link_da_reuniao = {"staticValue": "{{ fetched_objects.fetched_object_136060215.hs_meeting_body }}"
- Esperar 1441 MINUTES
- Enviar SMS (Sakari)

## ⚪ Disparo ao mover negócio de: Apresentação em Dianta  (id 1814555935, objeto: Negócio)
- **Entra quando:** EVENT_BASED
- Ação de app externo

## ⚪ Disparo_ebook_retorno_sobre_investimento  (id 1679361180, objeto: Contato)
- **Entra quando:** EVENT_BASED
- Enviar SMS (Sakari)

## ⚪ Enviar um e-mail de acompanhamento após o envio do formulário  (id 1609805330, objeto: Contato)
- **Entra quando:** None  None
- Enviar e-mail

## ⚪ Enviar um e-mail de acompanhamento após o envio do formulário  (id 1679373459, objeto: Contato)
- **Entra quando:** None  None

## ⚪ Follow-up - Ciclo de vendas - Médio Prazo  (id 1668637994, objeto: Negócio)
- **Entra quando:** dealstage IS_ANY_OF ['1010563861']; createdate IS_BETWEEN None
- Enviar SMS (Sakari)
- Ramificação
- Atualizar campo: dealstage = {"staticValue": "1010563861", "type": "STATIC_VALUE"}

## ⚪ Lead_back_up_to_mql 2  (id 1662198850, objeto: Negócio)
- **Entra quando:** createdate IS_BETWEEN None; dealstage IS_ANY_OF ['1010563861']; mql_content_1 IS_UNKNOWN None
- Atualizar campo: dealstage = {"staticValue": "qualifiedtobuy", "type": "STATIC_VALUE"}

## ⚪ Nutrição MQLs - Etapa 1  (id 1655301981, objeto: Negócio)
- **Entra quando:** dealstage IS_ANY_OF ['1010563861']; createdate IS_BETWEEN None; mql_content_1 IS_UNKNOWN None
- Esperar 7200 MINUTES
- Enviar SMS (Sakari)
- Atualizar campo: mql_content_1 = {"staticAppendValue": "Conteúdo 1", "type": "STATIC_APPEND_VALUE"}
- Esperar 10080 MINUTES
- Enviar SMS (Sakari)
- Atualizar campo: mql_content_1 = {"staticAppendValue": "Conteúdo 2", "type": "STATIC_APPEND_VALUE"}
- Esperar 14400 MINUTES
- Enviar SMS (Sakari)
- Atualizar campo: mql_content_1 = {"staticAppendValue": "Conteúdo 3", "type": "STATIC_APPEND_VALUE"}

## ⚪ Nutrição MQLs - Etapa 2  (id 1657287345, objeto: Negócio)
- **Entra quando:** dealstage IS_ANY_OF ['1010563861']; createdate IS_BETWEEN None; dealname IS_EQUAL_TO ['TESTE MQL']
- Esperar 1 MINUTES
- Enviar SMS (Sakari)
- Atualizar campo: mql_content_1 = {"staticAppendValue": "Conteúdo 1", "type": "STATIC_APPEND_VALUE"}

## ⚪ Nutrição Perdidos - Educacional  (id 1657658551, objeto: Negócio)
- **Entra quando:** dealstage IS_ANY_OF ['closedlost']; createdate IS_BETWEEN None; createdate IS_BEFORE None
- Esperar 10 MINUTES
- Enviar SMS (Sakari)
- Atualizar campo: nutricao_perdidos_1 = {"staticValue": "true", "type": "STATIC_VALUE"}
- Esperar 21600 MINUTES
- Enviar SMS (Sakari)
- Atualizar campo: nutricao_perdidos_2 = {"staticValue": "true", "type": "STATIC_VALUE"}
- Ramificação

## ⚪ O pipeline é "Pipeline de vendas", a fase do negócio é "Agendar reunião"  (id 1608951687, objeto: Negócio)
- **Entra quando:** pipeline IS_ANY_OF ['default']; dealstage IS_ANY_OF ['contractsent']
- Criar tarefa: "[Agendar reunião] Agendar reunião comercial"

## ⚪ O pipeline é "Pipeline de vendas", a fase do negócio é "Conexão"  (id 1607886636, objeto: Negócio)
- **Entra quando:** pipeline IS_ANY_OF ['default']; dealstage IS_ANY_OF ['presentationscheduled']
- Criar tarefa: "[Conexão] Agendar reunião "

## ⚪ O pipeline é "Pipeline de vendas", a fase do negócio é "Mapeamento"  (id 1613013554, objeto: Negócio)
- **Entra quando:** pipeline IS_ANY_OF ['default']; dealstage IS_ANY_OF ['decisionmakerboughtin']
- Criar tarefa: "[Mapeamento] FUP "

## ⚪ Vendas - Disparo - Ebooks  (id 1668917632, objeto: Negócio)
- **Entra quando:** dealstage IS_ANY_OF ['closedlost', '1010563861', 'qualifiedtobuy']; createdate IS_BEFORE None
- Esperar 4320 MINUTES
- Enviar SMS (Sakari)
- Atualizar campo: nutricao_perdidos_1 = {"staticValue": "true", "type": "STATIC_VALUE"}
- Esperar 21600 MINUTES
- Atualizar campo: nutricao_perdidos_2 = {"staticValue": "true", "type": "STATIC_VALUE"}
- Ramificação
- Enviar SMS (Sakari)

## ⚪ Vendas - Disparo 1  (id 1818579303, objeto: Negócio)
- **Entra quando:** dealstage IS_ANY_OF ['1010563861']; createdate IS_BETWEEN None
- Atualizar campo: mql_content_1 = {"staticAppendValue": "Conteúdo 1", "type": "STATIC_APPEND_VALUE"}
- Enviar SMS (Sakari)
- Atualizar campo: dealstage = {"staticValue": "1010563861", "type": "STATIC_VALUE"}

## ⚪ Vendas - Disparo 2  (id 1822348377, objeto: Negócio)
- **Entra quando:** dealstage IS_ANY_OF ['1010563861']; createdate IS_BETWEEN None
- Atualizar campo: mql_content_1 = {"staticAppendValue": "Conteúdo 1", "type": "STATIC_APPEND_VALUE"}
- Enviar SMS (Sakari)
- Atualizar campo: dealstage = {"staticValue": "1010563861", "type": "STATIC_VALUE"}

## ⚪ Vendas - Disparo 3  (id 1825645401, objeto: Negócio)
- **Entra quando:** dealstage IS_ANY_OF ['1010563861']; createdate IS_BETWEEN None
- Atualizar campo: mql_content_1 = {"staticAppendValue": "Conteúdo 1", "type": "STATIC_APPEND_VALUE"}
- Enviar SMS (Sakari)
- Atualizar campo: dealstage = {"staticValue": "1010563861", "type": "STATIC_VALUE"}

## ⚪ Vendas - Disparo 4  (id 1827333417, objeto: Negócio)
- **Entra quando:** dealstage IS_ANY_OF ['1010563861']; createdate IS_BETWEEN None
- Atualizar campo: mql_content_1 = {"staticAppendValue": "Conteúdo 1", "type": "STATIC_APPEND_VALUE"}
- Enviar SMS (Sakari)
- Atualizar campo: dealstage = {"staticValue": "1010563861", "type": "STATIC_VALUE"}

## ⚪ Vendas - Disparo Mês 03  (id 1788182394, objeto: Negócio)
- **Entra quando:** dealstage IS_ANY_OF ['1010563861']; createdate IS_BETWEEN None
- Atualizar campo: mql_content_1 = {"staticAppendValue": "Conteúdo 1", "type": "STATIC_APPEND_VALUE"}
- Enviar SMS (Sakari)
- Atualizar campo: dealstage = {"staticValue": "1010563861", "type": "STATIC_VALUE"}

## ⚪ Vendas - Perdidos  (id 1865193393, objeto: Negócio)
- **Entra quando:** dealstage IS_ANY_OF ['closedlost']; createdate IS_BETWEEN None; closed_lost_reason IS_ANY_OF ['Achou caro']
- Atualizar campo: mql_content_1 = {"staticAppendValue": "Conteúdo 1", "type": "STATIC_APPEND_VALUE"}
- Enviar SMS (Sakari)
- Atualizar campo: dealstage = {"staticValue": "1010563861", "type": "STATIC_VALUE"}
