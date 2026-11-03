# Campanhas de WhatsApp do HubSpot (recriadas como rascunho)

Recriadas no CRM como workflows **manuais**: filtre os negócios numa visão com os critérios abaixo, selecione e use o comando do workflow. O envio vai para o webhook n8n *[Vendas Soberana] Envio WhatsApp das campanhas (CRM) — DESLIGADO*; enquanto ele estiver desligado nada é enviado e o workflow para antes de alterar campos. Nenhum destes workflows está ativo.

## 🟢 Vendas - Disparo Mensal  (HubSpot 1718264368)
- **Quem entrava (lista do HubSpot):**
  - dealstage IS_ANY_OF ['MQL_INATIVO', 'LEAD'] E createdate IS_BEFORE hoje-29 dias E createdate IS_BETWEEN hoje-32d → hoje+0d
- Enviar WhatsApp com template `disparo_mes09`
- Alterar `stage` = "MQL_INATIVO"
- Alterar `mqlContent1` = ["CONTEUDO_1"]

## 🟢 Vendas - Disparo Trimestral  (HubSpot 1720279931)
- **Quem entrava (lista do HubSpot):**
  - dealstage IS_ANY_OF ['MQL_INATIVO', 'LEAD'] E createdate IS_BEFORE hoje-89 dias E createdate IS_BETWEEN hoje-92d → hoje+0d
- Enviar WhatsApp com template `disparo_08_11`
- Alterar `stage` = "MQL_INATIVO"
- Alterar `mqlContent1` = ["CONTEUDO_1"]

## 🟢 Vendas - Disparo Semestral  (HubSpot 1720279935)
- **Quem entrava (lista do HubSpot):**
  - dealstage IS_ANY_OF ['MQL_INATIVO', 'LEAD'] E createdate IS_BEFORE hoje-179 dias E createdate IS_BETWEEN hoje-185d → hoje+0d
- Enviar WhatsApp com template `disparo_11_08_1`
- Alterar `stage` = "MQL_INATIVO"
- Alterar `mqlContent1` = ["CONTEUDO_3"]

## 🟢 Vendas - Disparo Anual  (HubSpot 1720279936)
- **Quem entrava (lista do HubSpot):**
  - dealstage IS_ANY_OF ['MQL_INATIVO', 'LEAD'] E createdate IS_BEFORE hoje-362 dias E createdate IS_BETWEEN hoje-368d → hoje+0d
- Enviar WhatsApp com template `disparo_08_11_3`
- Alterar `stage` = "MQL_INATIVO"
- Alterar `mqlContent1` = ["CONTEUDO_3"]

## ⚪ Vendas - Disparo Mês 03  (HubSpot 1788182394)
- **Quem entrava (lista do HubSpot):**
  - dealstage IS_ANY_OF ['MQL_INATIVO'] E createdate IS_BETWEEN {'year': 2026, 'month': 3, 'day': 1} → {'year': 2026, 'month': 4, 'day': 20}
- Enviar WhatsApp com template `chamada_09_03`
- Alterar `stage` = "MQL_INATIVO"
- Alterar `mqlContent1` = ["CONTEUDO_1"]

## ⚪ Vendas - Disparo 1  (HubSpot 1818579303)
- **Quem entrava (lista do HubSpot):**
  - dealstage IS_ANY_OF ['MQL_INATIVO'] E createdate IS_BETWEEN {'year': 2026, 'month': 3, 'day': 1} → {'year': 2026, 'month': 4, 'day': 20}
- Enviar WhatsApp com template `chamada_09_03`
- Alterar `stage` = "MQL_INATIVO"
- Alterar `mqlContent1` = ["CONTEUDO_1"]

## ⚪ Vendas - Disparo 2  (HubSpot 1822348377)
- **Quem entrava (lista do HubSpot):**
  - dealstage IS_ANY_OF ['MQL_INATIVO'] E createdate IS_BETWEEN {'year': 2026, 'month': 1, 'day': 1} → {'year': 2026, 'month': 2, 'day': 28}
- Enviar WhatsApp com template `chamada_09_03`
- Alterar `stage` = "MQL_INATIVO"
- Alterar `mqlContent1` = ["CONTEUDO_1"]

## ⚪ Vendas - Disparo 3  (HubSpot 1825645401)
- **Quem entrava (lista do HubSpot):**
  - dealstage IS_ANY_OF ['MQL_INATIVO'] E createdate IS_BETWEEN {'year': 2026, 'month': 1, 'day': 1} → {'year': 2026, 'month': 2, 'day': 28}
- Enviar WhatsApp com template `22_02_disparo`
- Alterar `stage` = "MQL_INATIVO"
- Alterar `mqlContent1` = ["CONTEUDO_1"]

## ⚪ Vendas - Disparo 4  (HubSpot 1827333417)
- **Quem entrava (lista do HubSpot):**
  - dealstage IS_ANY_OF ['MQL_INATIVO'] E createdate IS_BETWEEN {'year': 2026, 'month': 3, 'day': 1} → {'year': 2026, 'month': 5, 'day': 16}
- Enviar WhatsApp com template `22_02_disparo`
- Alterar `stage` = "MQL_INATIVO"
- Alterar `mqlContent1` = ["CONTEUDO_1"]

## 🟢 Vendas - Disparo 13.08.2026 - MQLs  (HubSpot 1865193307)
- **Quem entrava (lista do HubSpot):**
  - dealstage IS_ANY_OF ['MQL_INATIVO'] E createdate IS_BETWEEN {'year': 2026, 'month': 1, 'day': 1} → {'year': 2026, 'month': 7, 'day': 31}
- Enviar WhatsApp com template `disparo`
- Alterar `stage` = "MQL_INATIVO"
- Alterar `mqlContent1` = ["CONTEUDO_1"]

## ⚪ Vendas - Perdidos  (HubSpot 1865193393)
- **Quem entrava (lista do HubSpot):**
  - dealstage IS_ANY_OF ['NEGOCIO_PERDIDO'] E createdate IS_BETWEEN {'year': 2026, 'month': 1, 'day': 1} → {'year': 2026, 'month': 7, 'day': 31} E closed_lost_reason IS_ANY_OF ['Achou caro']
- Enviar WhatsApp com template `disparo_perdidos`
- Alterar `stage` = "MQL_INATIVO"
- Alterar `mqlContent1` = ["CONTEUDO_1"]

## 🟢 Vendas - Disparo - Inicio do ano  (HubSpot 1757370277)
- **Quem entrava (lista do HubSpot):**
  - dealstage IS_ANY_OF ['AGENDAR_REUNIAO', 'ALTERACAO_DO_ESCOPO', 'PRE_PROPOSTA_ENVIADA', 'CONTRATO', 'ACCOUNT_MANAGEMENT', 'NEGOCIACAO', 'APRESENTACAO', 'DEFININDO_ESCOPO', 'RELACIONAMENTO']
- Alterar no contato associado `lifecyclestage` = salesqualifiedlead

## 🟢 Vendas - Disparo Lite - Tech Operations Lite  (HubSpot 1664923490)
- **Quem entrava (lista do HubSpot):**
  - dealstage IS_ANY_OF ['NEGOCIO_PERDIDO'] E closed_lost_reason IS_ANY_OF ['Achou caro'] E createdate IS_BETWEEN hoje-365d → hoje+0d
- Esperar 4320 MINUTES
- Enviar WhatsApp com template `oferta_lite_perdido`
- Alterar `nutricaoPerdidos1` = true
- Ramificação (?) — no CRM segue o 1º ramo
- Esperar 21600 MINUTES
- Enviar WhatsApp com template `video_lite_oferta`
- Alterar `nutricaoPerdidos2` = true

## ⚪ Vendas - Disparo - Ebooks  (HubSpot 1668917632)
- **Quem entrava (lista do HubSpot):**
  - dealstage IS_ANY_OF ['NEGOCIO_PERDIDO', 'MQL_INATIVO', 'LEAD'] E createdate IS_BEFORE hoje-35 dias
- Esperar 4320 MINUTES
- Enviar WhatsApp com template `oferta_lite_perdido`
- Alterar `nutricaoPerdidos1` = true
- Ramificação (?) — no CRM segue o 1º ramo
- Esperar 21600 MINUTES
- Enviar WhatsApp com template `video_lite_oferta`
- Alterar `nutricaoPerdidos2` = true

## ⚪ Nutrição MQLs - Etapa 1  (HubSpot 1655301981)
- **Quem entrava (lista do HubSpot):**
  - dealstage IS_ANY_OF ['MQL_INATIVO'] E createdate IS_BETWEEN hoje-365d → hoje+0d E mql_content_1 IS_UNKNOWN 
- Esperar 7200 MINUTES
- Enviar WhatsApp com template `mql_1_06_09_2025`
- Alterar `mqlContent1` = ["CONTEUDO_1"]
- Esperar 10080 MINUTES
- Enviar WhatsApp com template `mql_2_06_09_2025`
- Alterar `mqlContent1` = ["CONTEUDO_2"]
- Esperar 14400 MINUTES
- Enviar WhatsApp com template `mql_3_06_09_2025`
- Alterar `mqlContent1` = ["CONTEUDO_3"]

## ⚪ Nutrição MQLs - Etapa 2  (HubSpot 1657287345)
- **Quem entrava (lista do HubSpot):**
  - dealstage IS_ANY_OF ['MQL_INATIVO'] E createdate IS_BETWEEN hoje-365d → hoje+0d E dealname IS_EQUAL_TO ['TESTE MQL']
- Esperar 1 MINUTES
- Enviar WhatsApp com template `mql_1_ofc`
- Alterar `mqlContent1` = ["CONTEUDO_1"]

## ⚪ Nutrição Perdidos - Educacional  (HubSpot 1657658551)
- **Quem entrava (lista do HubSpot):**
  - dealstage IS_ANY_OF ['NEGOCIO_PERDIDO'] E createdate IS_BETWEEN hoje-180d → hoje+0d E createdate IS_BEFORE hoje-60 dias
- Esperar 10 MINUTES
- Enviar WhatsApp com template `nutriao_lead_perdido`
- Alterar `nutricaoPerdidos1` = true
- Ramificação (?) — no CRM segue o 1º ramo
- Esperar 21600 MINUTES
- Enviar WhatsApp com template `nutricao_perdidos_02`
- Alterar `nutricaoPerdidos2` = true

## ⚪ Follow-up - Ciclo de vendas - Médio Prazo  (HubSpot 1668637994)
- **Quem entrava (lista do HubSpot):**
  - dealstage IS_ANY_OF ['MQL_INATIVO'] E createdate IS_BETWEEN hoje-90d → hoje+0d
- Enviar WhatsApp com template `follow_up_03_meses`
- Ramificação (?) — no CRM segue o 1º ramo
- Alterar `stage` = "MQL_INATIVO"

## ⚪ Lead_back_up_to_mql 2  (HubSpot 1662198850)
- **Quem entrava (lista do HubSpot):**
  - createdate IS_BETWEEN hoje-365d → hoje+0d E dealstage IS_ANY_OF ['MQL_INATIVO'] E mql_content_1 IS_UNKNOWN 
- Alterar `stage` = "LEAD"

# Workflows do HubSpot NÃO recriados (e por quê)

| HubSpot | Status lá | Motivo |
|---|---|---|
| Comunicação - Teste SMS / Teste envio de SMS (1638971011, 1639296538) | 🟢 | Testes manuais de SMS pelo app Sakari; sem uso em produção. |
| Comunicação - Teste SMS 2 (1639275905) | 🟢 | Teste (espera 1 min + ação 0-29 de app). |
| Comunicação - SMS 1 h / 2 h antes da reunião (1641301354, 1639293784) | 🟢/⚪ | Dependem da agenda de reuniões do HubSpot (Meetings) e do Sakari; recriar quando a agenda estiver integrada ao CRM. |
| Enviar e-mail de acompanhamento após o formulário (1691027576, 1691810433, 1609805330, 1679373459, …) | 🟢/⚪ | Disparados por envio de formulário do HubSpot; o CRM não tem formulários. Recriar junto com os formulários (ex.: webhook do site → CRM). |
| Disparo_ebook_retorno_sobre_investimento (1679361180) | ⚪ | Baseado em evento de formulário/e-book do HubSpot. |
| Disparo ao mover negócio de: Apresentação em Dianta (1814555935) | ⚪ | Ação de app externo (1-9488285) sem equivalente. |
| O pipeline é "Pipeline de vendas", a fase é "Relacionamento" (1629728102) | 🟢 | Não tem nenhuma ação no HubSpot. |
