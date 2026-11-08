import { styled } from '@linaria/react';
import { useState } from 'react';
import { CoreObjectNameSingular } from 'twenty-shared/types';
import { IconCalendarEvent } from 'twenty-ui/display';
import { Button } from 'twenty-ui/input';
import { themeCssVariables } from 'twenty-ui/theme-constants';

import { ScheduleMeetingModal } from '@/activities/calendar/components/ScheduleMeetingModal';
import { useTargetRecord } from '@/ui/layout/contexts/useTargetRecord';

const StyledBar = styled.div<{ centered?: boolean }>`
  display: flex;
  justify-content: ${({ centered }) => (centered ? 'center' : 'flex-start')};
  padding: ${themeCssVariables.spacing[3]} ${themeCssVariables.spacing[6]} 0;
`;

const SCHEDULABLE_OBJECTS: string[] = [
  CoreObjectNameSingular.Opportunity,
  CoreObjectNameSingular.Person,
  CoreObjectNameSingular.Company,
];

type ScheduleMeetingButtonProps = {
  objectNameSingular: string;
  recordId: string;
  centered?: boolean;
};

// Vendas Soberana: "Agendar reunião" (like HubSpot's Meeting button on a record) — opens the in-CRM
// scheduling window. Shown on deals, people and companies.
export const ScheduleMeetingButton = ({
  objectNameSingular,
  recordId,
  centered,
}: ScheduleMeetingButtonProps) => {
  const [isOpen, setIsOpen] = useState(false);

  if (!SCHEDULABLE_OBJECTS.includes(objectNameSingular)) {
    return null;
  }

  return (
    <StyledBar centered={centered}>
      <Button
        Icon={IconCalendarEvent}
        title="Agendar reunião"
        variant="primary"
        accent="blue"
        size="small"
        onClick={() => setIsOpen(true)}
      />
      {isOpen && (
        <ScheduleMeetingModal
          objectNameSingular={objectNameSingular}
          recordId={recordId}
          onClose={() => setIsOpen(false)}
        />
      )}
    </StyledBar>
  );
};

// Calendar tab of a record
export const ScheduleMeetingButtons = () => {
  const targetRecord = useTargetRecord();

  return (
    <ScheduleMeetingButton
      objectNameSingular={targetRecord.targetObjectNameSingular}
      recordId={targetRecord.id}
    />
  );
};
