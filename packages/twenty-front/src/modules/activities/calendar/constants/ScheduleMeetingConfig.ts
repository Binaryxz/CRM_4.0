// Vendas Soberana: sellers who can be booked from the "Agendar reunião" window. Key = CRM "Responsável"
// option; calUser/slug = their public Cal.com booking page (no secret: the same data as cal.com/<user>/<slug>).
// A seller without Cal.com yet has calUser null and falls back to DEFAULT_SELLER.
export const SCHEDULE_MEETING_SELLERS: Record<
  string,
  { name: string; calUser: string | null; slug: string }
> = {
  GABRIEL_SANTOS: {
    name: 'Gabriel',
    calUser: 'gabriel-oliveira-santos-enmyg1',
    slug: 'reuniao-binary-xz',
  },
  ALINE_CRISTINA_VIEIRA: {
    name: 'Aline',
    calUser: 'aline-cristina-vieira-mdimii',
    slug: '30min',
  },
};

export const SCHEDULE_MEETING_DEFAULT_SELLER = 'GABRIEL_SANTOS';

export const SCHEDULE_MEETING_DURATION_MINUTES = 30;

export const CAL_API_URL = 'https://api.cal.com/v2';
