import { styled } from '@linaria/react';
import { CoreObjectNameSingular } from 'twenty-shared/types';
import { isDefined, isNonEmptyString } from 'twenty-shared/utils';
import { IconCalendarEvent } from 'twenty-ui/display';
import { Button } from 'twenty-ui/input';
import { themeCssVariables } from 'twenty-ui/theme-constants';

import { useFindManyRecords } from '@/object-record/hooks/useFindManyRecords';
import { useTargetRecord } from '@/ui/layout/contexts/useTargetRecord';

type ScheduleLink = { url: string; label: string };

type DealWithScheduleLinks = {
  id: string;
  agendarReuniao?: {
    primaryLinkUrl?: string | null;
    primaryLinkLabel?: string | null;
    secondaryLinks?: { url?: string | null; label?: string | null }[] | null;
  } | null;
};

const StyledBar = styled.div`
  align-items: center;
  display: flex;
  flex-wrap: wrap;
  gap: ${themeCssVariables.spacing[2]};
  padding: ${themeCssVariables.spacing[4]} ${themeCssVariables.spacing[6]} 0;
`;

// Vendas Soberana: "Agendar reunião" buttons on the record Calendar tab. They open the sellers' Cal.com
// booking pages kept in the deal field "Agendar reunião" (owner first; filled by the n8n flow "Links de
// agenda nos negócios"). On a person or company the most recently updated deal is used.
export const ScheduleMeetingButtons = () => {
  const targetRecord = useTargetRecord();
  const objectName = targetRecord.targetObjectNameSingular;

  const filter =
    objectName === CoreObjectNameSingular.Opportunity
      ? { id: { eq: targetRecord.id } }
      : objectName === CoreObjectNameSingular.Person
        ? { pointOfContactId: { eq: targetRecord.id } }
        : objectName === CoreObjectNameSingular.Company
          ? { companyId: { eq: targetRecord.id } }
          : undefined;

  const { records } = useFindManyRecords<DealWithScheduleLinks & { __typename: string }>({
    objectNameSingular: CoreObjectNameSingular.Opportunity,
    filter,
    orderBy: [{ updatedAt: 'DescNullsLast' }],
    limit: 1,
    recordGqlFields: { id: true, agendarReuniao: true },
    skip: !isDefined(filter),
  });

  const field = records?.[0]?.agendarReuniao;
  const links: ScheduleLink[] = [
    { url: field?.primaryLinkUrl ?? '', label: field?.primaryLinkLabel ?? '' },
    ...(field?.secondaryLinks ?? []).map((link) => ({
      url: link?.url ?? '',
      label: link?.label ?? '',
    })),
  ].filter((link) => isNonEmptyString(link.url));

  if (links.length === 0) {
    return null;
  }

  return (
    <StyledBar>
      {links.map((link, index) => (
        <Button
          key={link.url}
          Icon={IconCalendarEvent}
          title={
            links.length === 1
              ? 'Agendar reunião'
              : `Agendar · ${link.label || index + 1}`
          }
          variant={index === 0 ? 'primary' : 'secondary'}
          accent={index === 0 ? 'blue' : 'default'}
          size="small"
          onClick={() => window.open(link.url, '_blank', 'noopener')}
        />
      ))}
    </StyledBar>
  );
};
