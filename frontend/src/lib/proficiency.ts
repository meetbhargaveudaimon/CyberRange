export const PROFICIENCY = ['Not Started', 'Introduced', 'Practising', 'Demonstrated', 'Proficient'] as const;
export type Proficiency = (typeof PROFICIENCY)[number];
