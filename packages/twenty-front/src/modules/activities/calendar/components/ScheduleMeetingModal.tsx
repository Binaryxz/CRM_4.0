import { styled } from '@linaria/react';
import { useEffect, useMemo, useState } from 'react';
import { createPortal } from 'react-dom';
import { CoreObjectNameSingular } from 'twenty-shared/types';
import { isDefined } from 'twenty-shared/utils';
import { Button } from 'twenty-ui/input';
import { themeCssVariables } from 'twenty-ui/theme-constants';

import {
  CAL_API_URL,
  SCHEDULE_MEETING_DEFAULT_SELLER,
  SCHEDULE_MEETING_DURATION_MINUTES,
  SCHEDULE_MEETING_SELLERS,
} from '@/activities/calendar/constants/ScheduleMeetingConfig';
import { useCreateOneRecord } from '@/object-record/hooks/useCreateOneRecord';
import { useFindManyRecords } from '@/object-record/hooks/useFindManyRecords';
import { useUpdateOneRecord } from '@/object-record/hooks/useUpdateOneRecord';

type ScheduleMeetingModalProps = {
  objectNameSingular: string;
  recordId: string;
  onClose: () => void;
};

type DealRecord = {
  __typename: string;
  id: string;
  name?: string | null;
  responsavel?: string | null;
  pointOfContactId?: string | null;
};

type PersonRecord = {
  __typename: string;
  id: string;
  name?: { firstName?: string | null; lastName?: string | null } | null;
  emails?: { primaryEmail?: string | null } | null;
};

type MeetingRecord = {
  __typename: string;
  id: string;
  local?: string | null;
  notasInternas?: string | null;
};

type Slots = { livres: string[]; proximos: { date: string; livres: string[] }[] };

const WEEKDAYS = [
  'domingo',
  'segunda-feira',
  'terça-feira',
  'quarta-feira',
  'quinta-feira',
  'sexta-feira',
  'sábado',
];

const isEmail = (value: string) => /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(value);

const cleanName = (value: string) => value.replace(/\s*-\s*\[BC\]\s*$/, '').trim();

const addDays = (day: string, days: number) =>
  new Date(new Date(`${day}T12:00:00Z`).getTime() + days * 864e5)
    .toISOString()
    .slice(0, 10);

const todayInSaoPaulo = () =>
  new Date(Date.now() - 3 * 3600e3).toISOString().slice(0, 10);

const formatDay = (day: string) => `${day.slice(8, 10)}/${day.slice(5, 7)}`;

const StyledOverlay = styled.div`
  align-items: center;
  background: rgba(0, 0, 0, 0.45);
  display: flex;
  inset: 0;
  justify-content: center;
  position: fixed;
  z-index: 3000;
`;

const StyledDialog = styled.div`
  background: ${themeCssVariables.background.primary};
  border: 1px solid ${themeCssVariables.border.color.medium};
  border-radius: ${themeCssVariables.border.radius.md};
  box-shadow: ${themeCssVariables.boxShadow.strong};
  color: ${themeCssVariables.font.color.primary};
  display: flex;
  flex-direction: column;
  max-height: 90vh;
  max-width: calc(100vw - 32px);
  width: 560px;
`;

const StyledHeader = styled.div`
  align-items: center;
  border-bottom: 1px solid ${themeCssVariables.border.color.light};
  display: flex;
  font-size: ${themeCssVariables.font.size.lg};
  font-weight: 600;
  justify-content: space-between;
  padding: ${themeCssVariables.spacing[4]} ${themeCssVariables.spacing[5]};
`;

const StyledBody = styled.div`
  display: flex;
  flex-direction: column;
  gap: ${themeCssVariables.spacing[3]};
  overflow-y: auto;
  padding: ${themeCssVariables.spacing[4]} ${themeCssVariables.spacing[5]};
`;

const StyledRow = styled.div`
  display: flex;
  gap: ${themeCssVariables.spacing[3]};
  > * {
    flex: 1;
  }
`;

const StyledLabel = styled.label`
  color: ${themeCssVariables.font.color.secondary};
  display: flex;
  flex-direction: column;
  font-size: ${themeCssVariables.font.size.sm};
  gap: ${themeCssVariables.spacing[1]};
`;

const StyledInput = styled.input`
  background: ${themeCssVariables.background.secondary};
  border: 1px solid ${themeCssVariables.border.color.medium};
  border-radius: ${themeCssVariables.border.radius.sm};
  color: ${themeCssVariables.font.color.primary};
  font-family: inherit;
  font-size: ${themeCssVariables.font.size.md};
  padding: ${themeCssVariables.spacing[2]};
`;

const StyledSelect = styled.select`
  background: ${themeCssVariables.background.secondary};
  border: 1px solid ${themeCssVariables.border.color.medium};
  border-radius: ${themeCssVariables.border.radius.sm};
  color: ${themeCssVariables.font.color.primary};
  font-family: inherit;
  font-size: ${themeCssVariables.font.size.md};
  padding: ${themeCssVariables.spacing[2]};
`;

const StyledTextArea = styled.textarea`
  background: ${themeCssVariables.background.secondary};
  border: 1px solid ${themeCssVariables.border.color.medium};
  border-radius: ${themeCssVariables.border.radius.sm};
  color: ${themeCssVariables.font.color.primary};
  font-family: inherit;
  font-size: ${themeCssVariables.font.size.md};
  min-height: 72px;
  padding: ${themeCssVariables.spacing[2]};
  resize: vertical;
`;

const StyledHint = styled.div`
  color: ${themeCssVariables.font.color.tertiary};
  font-size: ${themeCssVariables.font.size.sm};
`;

const StyledError = styled.div`
  background: ${themeCssVariables.background.danger};
  border-radius: ${themeCssVariables.border.radius.sm};
  font-size: ${themeCssVariables.font.size.sm};
  padding: ${themeCssVariables.spacing[2]};
`;

const StyledChips = styled.div`
  display: flex;
  flex-wrap: wrap;
  gap: ${themeCssVariables.spacing[1]};
`;

const StyledChip = styled.button`
  background: ${themeCssVariables.background.tertiary};
  border: 1px solid ${themeCssVariables.border.color.medium};
  border-radius: ${themeCssVariables.border.radius.sm};
  color: ${themeCssVariables.font.color.primary};
  cursor: pointer;
  font-family: inherit;
  font-size: ${themeCssVariables.font.size.sm};
  padding: 2px 8px;
`;

const StyledFooter = styled.div`
  border-top: 1px solid ${themeCssVariables.border.color.light};
  display: flex;
  gap: ${themeCssVariables.spacing[2]};
  justify-content: flex-end;
  padding: ${themeCssVariables.spacing[3]} ${themeCssVariables.spacing[5]};
`;

const StyledClose = styled.button`
  background: none;
  border: none;
  color: ${themeCssVariables.font.color.tertiary};
  cursor: pointer;
  font-size: 20px;
`;

// Vendas Soberana: HubSpot-like "Schedule a meeting" window on deal / person / company records. Books the
// seller's Cal.com event (Google Calendar + Google Meet, invite e-mailed to the client) through Cal.com's
// public booking API — no key in the browser — and records the result in the CRM with the user's own
// session: contact e-mail, a Note on the deal with the message to send; the Reunião itself is created by
// the n8n flow "Agendamento Cal.com → CRM" from Cal.com's webhook (metadata.dealId), which also sends Felipe.
export const ScheduleMeetingModal = ({
  objectNameSingular,
  recordId,
  onClose,
}: ScheduleMeetingModalProps) => {
  const dealFilter =
    objectNameSingular === CoreObjectNameSingular.Opportunity
      ? { id: { eq: recordId } }
      : objectNameSingular === CoreObjectNameSingular.Person
        ? { pointOfContactId: { eq: recordId } }
        : { companyId: { eq: recordId } };

  const { records: deals, loading: dealsLoading } = useFindManyRecords<DealRecord>({
    objectNameSingular: CoreObjectNameSingular.Opportunity,
    filter: dealFilter,
    orderBy: [{ updatedAt: 'DescNullsLast' }],
    limit: 1,
    recordGqlFields: { id: true, name: true, responsavel: true, pointOfContactId: true },
  });
  const deal = deals?.[0];

  const personId =
    objectNameSingular === CoreObjectNameSingular.Person
      ? recordId
      : deal?.pointOfContactId ?? undefined;

  const { records: people } = useFindManyRecords<PersonRecord>({
    objectNameSingular: CoreObjectNameSingular.Person,
    filter: { id: { eq: personId ?? '00000000-0000-0000-0000-000000000000' } },
    limit: 1,
    recordGqlFields: { id: true, name: true, emails: true },
    skip: !isDefined(personId),
  });
  const person = people?.[0];

  const personName = person
    ? cleanName(
        [person.name?.firstName, person.name?.lastName].filter(Boolean).join(' '),
      )
    : '';
  const personEmail = person?.emails?.primaryEmail ?? '';

  const [seller, setSeller] = useState(SCHEDULE_MEETING_DEFAULT_SELLER);
  const [title, setTitle] = useState('');
  const [email, setEmail] = useState('');
  const [guests, setGuests] = useState('');
  const [day, setDay] = useState(addDays(todayInSaoPaulo(), 1));
  const [time, setTime] = useState('');
  const [description, setDescription] = useState('');
  const [internalNotes, setInternalNotes] = useState('');
  const [slots, setSlots] = useState<Slots | null>(null);
  const [slotsLoading, setSlotsLoading] = useState(false);
  const [error, setError] = useState('');
  const [booking, setBooking] = useState(false);
  const [bookingUid, setBookingUid] = useState<string | null>(null);
  const [bookingMeet, setBookingMeet] = useState('');
  const [message, setMessage] = useState('');
  const [copied, setCopied] = useState(false);
  const [initialized, setInitialized] = useState(false);

  // prefill once the deal/contact arrive: owner's calendar, client e-mail, "Binary XZ | <client>"
  useEffect(() => {
    if (initialized || dealsLoading) {
      return;
    }
    if (isDefined(personId) && !isDefined(person)) {
      return;
    }
    const owner = deal?.responsavel ?? '';
    if (SCHEDULE_MEETING_SELLERS[owner]?.calUser) {
      setSeller(owner);
    }
    setEmail(personEmail);
    setTitle(`Binary XZ | ${personName || cleanName(deal?.name ?? '')}`.trim());
    setInitialized(true);
  }, [initialized, dealsLoading, deal, person, personId, personEmail, personName]);

  const sellerConfig =
    SCHEDULE_MEETING_SELLERS[seller]?.calUser
      ? SCHEDULE_MEETING_SELLERS[seller]
      : SCHEDULE_MEETING_SELLERS[SCHEDULE_MEETING_DEFAULT_SELLER];

  // free times of the chosen day (and the next days) from the seller's Cal.com availability
  useEffect(() => {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(day) || !sellerConfig?.calUser) {
      return;
    }
    let cancelled = false;
    setSlotsLoading(true);
    setTime('');
    const url =
      `${CAL_API_URL}/slots?username=${sellerConfig.calUser}&eventTypeSlug=${sellerConfig.slug}` +
      `&start=${day}&end=${addDays(day, 14)}&timeZone=America/Sao_Paulo`;
    fetch(url, { headers: { 'cal-api-version': '2024-09-04' } })
      .then((response) => response.json())
      .then((json: { data?: Record<string, { start: string }[]> }) => {
        if (cancelled) {
          return;
        }
        const all = json.data ?? {};
        const hours = (list: { start: string }[]) =>
          list.map((slot) => slot.start.slice(11, 16));
        setSlots({
          livres: hours(all[day] ?? []),
          proximos: Object.keys(all)
            .filter((key) => key > day && (all[key] ?? []).length > 0)
            .sort()
            .slice(0, 4)
            .map((key) => ({ date: key, livres: hours(all[key]) })),
        });
      })
      .catch(() => !cancelled && setSlots({ livres: [], proximos: [] }))
      .finally(() => !cancelled && setSlotsLoading(false));
    return () => {
      cancelled = true;
    };
  }, [day, sellerConfig?.calUser, sellerConfig?.slug]);

  // after booking: wait for the Reunião (created from Cal.com's webhook) to read the Google Meet link
  const { records: meetings, refetch: refetchMeetings } =
    useFindManyRecords<MeetingRecord>({
      objectNameSingular: 'reuniao',
      filter: { notasInternas: { like: `%${bookingUid ?? 'nenhum'}%` } },
      limit: 1,
      recordGqlFields: { id: true, local: true, notasInternas: true },
      skip: !isDefined(bookingUid),
    });
  useEffect(() => {
    if (!isDefined(bookingUid) || meetings?.[0]?.local) {
      return;
    }
    const timer = setInterval(() => refetchMeetings?.(), 2500);
    const stop = setTimeout(() => clearInterval(timer), 30000);
    return () => {
      clearInterval(timer);
      clearTimeout(stop);
    };
  }, [bookingUid, meetings, refetchMeetings]);

  const meetLink = useMemo(() => {
    const local = meetings?.[0]?.local ?? '';
    if (/meet\.google\.com/.test(local)) {
      return local;
    }
    return bookingMeet;
  }, [meetings, bookingMeet]);

  const { createOneRecord: createNote } = useCreateOneRecord({
    objectNameSingular: CoreObjectNameSingular.Note,
  });
  const { createOneRecord: createNoteTarget } = useCreateOneRecord({
    objectNameSingular: CoreObjectNameSingular.NoteTarget,
  });
  const { createOneRecord: createPerson } = useCreateOneRecord({
    objectNameSingular: CoreObjectNameSingular.Person,
  });
  const { updateOneRecord } = useUpdateOneRecord();

  const buildMessage = (link: string) => {
    const weekday = WEEKDAYS[new Date(`${day}T12:00:00-03:00`).getUTCDay()];
    const firstName = (personName || '').split(' ')[0];
    return [
      `Olá${firstName ? `, ${firstName}` : ''}! Tudo certo 😊`,
      `Nossa reunião está agendada para ${weekday}, ${formatDay(day)} às ${time} (horário de Brasília).`,
      link ? `Link da reunião: ${link}` : '',
      `O convite também foi enviado para ${email.trim()}. Até lá!`,
    ]
      .filter(Boolean)
      .join('\n');
  };

  // keep the message in sync once the Meet link arrives
  useEffect(() => {
    if (isDefined(bookingUid)) {
      setMessage(buildMessage(meetLink));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [meetLink, bookingUid]);

  const handleBook = async () => {
    setError('');
    const clientEmail = email.trim().toLowerCase();
    if (!isEmail(clientEmail)) {
      setError('Informe o e-mail do cliente: o convite com o link do Meet vai para ele.');
      return;
    }
    if (!time) {
      setError('Escolha um horário livre.');
      return;
    }
    if (!sellerConfig?.calUser) {
      setError('Nenhuma agenda configurada no Cal.com.');
      return;
    }
    const cleanTitle = title.replace(/\s+/g, ' ').trim().replace(/^binary\s*xz\s*\|\s*/i, 'Binary XZ | ');
    const finalTitle =
      !cleanTitle || /^binary xz\s*\|?$/i.test(cleanTitle)
        ? `Binary XZ | ${personName || cleanName(deal?.name ?? '')}`
        : /^binary xz/i.test(cleanTitle)
          ? cleanTitle
          : `Binary XZ | ${cleanTitle}`;
    const guestList = guests
      .split(/[\s,;]+/)
      .map((value) => value.trim().toLowerCase())
      .filter(isEmail);
    setBooking(true);
    try {
      const response = await fetch(`${CAL_API_URL}/bookings`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'cal-api-version': '2024-08-13' },
        body: JSON.stringify({
          start: new Date(`${day}T${time}:00-03:00`).toISOString(),
          username: sellerConfig.calUser,
          eventTypeSlug: sellerConfig.slug,
          attendee: {
            name: personName || clientEmail,
            email: clientEmail,
            timeZone: 'America/Sao_Paulo',
            language: 'pt',
          },
          ...(guestList.length > 0 ? { guests: guestList } : {}),
          ...(description.trim()
            ? { bookingFieldsResponses: { notes: description.trim() } }
            : {}),
          metadata: {
            dealId: deal?.id ?? '',
            origem: 'crm-janela',
            titulo: finalTitle,
          },
        }),
      });
      const json = await response.json();
      if (!response.ok || json.status !== 'success') {
        const reason = json?.error?.message ?? json?.message ?? '';
        setError(
          /available|booking at this time/i.test(String(reason))
            ? 'Esse horário acabou de ser ocupado. Escolha outro.'
            : `O Cal.com não aceitou o agendamento: ${reason}`,
        );
        setBooking(false);
        return;
      }
      const data = json.data ?? {};
      setBookingMeet(
        /^https?:/.test(data.meetingUrl ?? '') ? data.meetingUrl : '',
      );
      setBookingUid(data.uid ?? null);

      // contact: fill the e-mail, or create the contact and link it to the deal
      if (isDefined(person) && !personEmail) {
        await updateOneRecord({
          objectNameSingular: CoreObjectNameSingular.Person,
          idToUpdate: person.id,
          updateOneRecordInput: { emails: { primaryEmail: clientEmail, additionalEmails: null } },
        });
      } else if (!isDefined(person) && isDefined(deal)) {
        const nameParts = cleanName(deal.name ?? '').split(' ');
        const created = await createPerson({
          name: { firstName: nameParts[0] || clientEmail, lastName: nameParts.slice(1).join(' ') },
          emails: { primaryEmail: clientEmail, additionalEmails: null },
        });
        if (isDefined(created?.id)) {
          await updateOneRecord({
            objectNameSingular: CoreObjectNameSingular.Opportunity,
            idToUpdate: deal.id,
            updateOneRecordInput: { pointOfContactId: created.id },
          });
        }
      }

      // note on the deal with the invitation (and internal notes, never sent to the client)
      if (isDefined(deal)) {
        const weekday = WEEKDAYS[new Date(`${day}T12:00:00-03:00`).getUTCDay()];
        const note = await createNote({
          title: `Convite da reunião — ${weekday}, ${formatDay(day)} às ${time}`,
          bodyV2: {
            markdown:
              `${finalTitle}\n\nAgenda: ${sellerConfig.name}\nCliente: ${clientEmail}` +
              (guestList.length > 0 ? `\nParticipantes: ${guestList.join(', ')}` : '') +
              (description.trim() ? `\n\nDescrição: ${description.trim()}` : '') +
              (internalNotes.trim() ? `\n\n**Notas internas:**\n${internalNotes.trim()}` : ''),
            blocknote: null,
          },
        });
        if (isDefined(note?.id)) {
          await createNoteTarget({ noteId: note.id, targetOpportunityId: deal.id });
        }
      }
    } catch (bookingError) {
      setError(`Não foi possível agendar: ${(bookingError as Error).message}`);
    }
    setBooking(false);
  };

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(message);
      setCopied(true);
      setTimeout(() => setCopied(false), 2500);
    } catch {
      setCopied(false);
    }
  };

  const activeSellers = Object.entries(SCHEDULE_MEETING_SELLERS);

  const content = isDefined(bookingUid) ? (
    <>
      <StyledBody>
        <div>✅ Reunião agendada. O convite com o link do Google Meet foi enviado para {email.trim()}.</div>
        <StyledLabel>
          Mensagem para enviar ao cliente no chat
          <StyledTextArea readOnly value={message} style={{ minHeight: 140 }} />
        </StyledLabel>
        {!meetLink && <StyledHint>Gerando o link do Meet…</StyledHint>}
        {meetLink && (
          <StyledHint>
            Link da reunião: <a href={meetLink} target="_blank" rel="noreferrer">{meetLink}</a>
          </StyledHint>
        )}
        <StyledHint>A reunião aparece neste card em alguns segundos e o Felipe entra na call no horário.</StyledHint>
      </StyledBody>
      <StyledFooter>
        <Button title={copied ? 'Copiado!' : 'Copiar mensagem'} variant="primary" accent="blue" onClick={handleCopy} />
        <Button title="Fechar" variant="secondary" onClick={onClose} />
      </StyledFooter>
    </>
  ) : (
    <>
      <StyledBody>
        <StyledLabel>
          Título
          <StyledInput value={title} onChange={(event) => setTitle(event.target.value)} />
        </StyledLabel>
        <StyledRow>
          <StyledLabel>
            Agenda de
            <StyledSelect value={seller} onChange={(event) => setSeller(event.target.value)}>
              {activeSellers.map(([key, config]) => (
                <option key={key} value={key}>
                  {config.name}
                  {config.calUser ? '' : ' (sem Cal.com: usa a agenda padrão)'}
                </option>
              ))}
            </StyledSelect>
          </StyledLabel>
          <StyledLabel>
            Local
            <StyledInput value="Google Meet" readOnly />
          </StyledLabel>
        </StyledRow>
        <StyledRow>
          <StyledLabel>
            Data
            <StyledInput type="date" value={day} min={todayInSaoPaulo()} onChange={(event) => setDay(event.target.value)} />
          </StyledLabel>
          <StyledLabel>
            Horário ({SCHEDULE_MEETING_DURATION_MINUTES} min)
            <StyledSelect value={time} onChange={(event) => setTime(event.target.value)} disabled={slotsLoading}>
              <option value="">
                {slotsLoading
                  ? 'Buscando horários livres…'
                  : (slots?.livres.length ?? 0) > 0
                    ? 'Escolha um horário livre'
                    : 'Sem horários livres neste dia'}
              </option>
              {(slots?.livres ?? []).map((slot) => (
                <option key={slot} value={slot}>
                  {slot}
                </option>
              ))}
            </StyledSelect>
          </StyledLabel>
        </StyledRow>
        {!slotsLoading && slots && slots.livres.length === 0 && slots.proximos.length > 0 && (
          <StyledHint>
            Próximos dias livres:
            <StyledChips>
              {slots.proximos.map((next) => (
                <StyledChip key={next.date} type="button" onClick={() => setDay(next.date)}>
                  {formatDay(next.date)} · {next.livres.length} horários
                </StyledChip>
              ))}
            </StyledChips>
          </StyledHint>
        )}
        <StyledLabel>
          E-mail do cliente
          <StyledInput type="email" value={email} placeholder="cliente@empresa.com" onChange={(event) => setEmail(event.target.value)} />
        </StyledLabel>
        <StyledLabel>
          Outros participantes (opcional, separados por vírgula)
          <StyledInput value={guests} placeholder="socio@empresa.com" onChange={(event) => setGuests(event.target.value)} />
        </StyledLabel>
        <StyledLabel>
          Descrição para o cliente (vai no convite)
          <StyledTextArea value={description} onChange={(event) => setDescription(event.target.value)} />
        </StyledLabel>
        <StyledLabel>
          Notas internas (só o time vê)
          <StyledTextArea value={internalNotes} onChange={(event) => setInternalNotes(event.target.value)} />
        </StyledLabel>
        {error && <StyledError>{error}</StyledError>}
      </StyledBody>
      <StyledFooter>
        <Button title="Cancelar" variant="secondary" onClick={onClose} />
        <Button
          title={booking ? 'Agendando…' : 'Agendar reunião'}
          variant="primary"
          accent="blue"
          disabled={booking || !initialized}
          onClick={handleBook}
        />
      </StyledFooter>
    </>
  );

  return createPortal(
    <StyledOverlay onClick={onClose}>
      <StyledDialog onClick={(event) => event.stopPropagation()}>
        <StyledHeader>
          Agendar reunião
          <StyledClose type="button" aria-label="Fechar" onClick={onClose}>
            ×
          </StyledClose>
        </StyledHeader>
        {content}
      </StyledDialog>
    </StyledOverlay>,
    document.body,
  );
};
