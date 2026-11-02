with base as (
 select c.id, c.display_id, c.status, coalesce(c.cached_label_list,'') labels, c.assignee_id, ct.name lead, ct.phone_number phone,
  (select max(m.created_at) from messages m where m.conversation_id=c.id and not m.private and m.message_type in (0,1)) last_at,
  (select max(m.id) from messages m where m.conversation_id=c.id) snap,
  (select count(*) from messages m where m.conversation_id=c.id and m.message_type=0 and coalesce(m.content,'') not like '%Conectado com sucesso%' and coalesce(m.content,'') not like '%QRCode%') recebidas,
  exists(select 1 from messages m where m.conversation_id=c.id and m.private and (m.content ilike '%não temos interesse%' or m.content ilike '%nao temos interesse%' or m.content ilike '%não tem interesse%' or m.content ilike '%encerrar%' or m.content ilike '%não chamar%' or m.content ilike '%nao chamar%')) nota_stop
 from conversations c join contacts ct on ct.id=c.contact_id
 where c.account_id=2 and c.inbox_id=59 and ct.phone_number ~ '^\+[0-9]{10,15}$')
select json_agg(x order by x.last_at desc) from (
 select b.id, b.display_id, b.lead, b.phone, b.labels, b.last_at, b.snap, u.name atribuido,
  (select u2.name from messages m2 join users u2 on u2.id=m2.sender_id and m2.sender_type='User' where m2.conversation_id=b.id and m2.message_type=1 order by m2.created_at desc limit 1) ultimo_agente,
  (select json_agg(t order by t.id) from (select m.id, to_char(m.created_at - interval '3 hour','DD/MM/YY HH24:MI') dt, case when m.private then 'NOTA' when m.message_type=0 then 'LEAD' else 'NOS' end quem,
       left(regexp_replace(coalesce(nullif(m.content,''),''),'\s+',' ','g'),350) txt,
       (select string_agg(case a.file_type when 0 then 'imagem' when 1 then 'audio' when 2 then 'video' else 'arquivo' end, ',') from attachments a where a.message_id=m.id) anexos
     from messages m where m.conversation_id=b.id and m.message_type in (0,1) order by m.id desc limit 25) t) msgs
 from base b left join users u on u.id=b.assignee_id
 where b.recebidas>0 and b.last_at between now()-interval '360 days' and now()-interval '8 days'
   and b.labels not ilike '%perdido%' and b.labels not like '%fup_desligado%' and b.status<>1 and not b.nota_stop
   and b.display_id not in (257716,250875,257847,255702,12962)
   and b.display_id not in (select display_id from n8n_fup_new)
 order by b.last_at desc limit LIMITE) x;
