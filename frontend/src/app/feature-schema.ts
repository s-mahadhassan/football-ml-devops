// Mirrors RAW_SCHEMA in backend/ml/features.py — keep both in sync
// (backend/tests/test_api.py checks the API side of the contract).
export type FieldValue = string | number | boolean | null;

export interface Feature {
  name: string;
  label: string;
  kind: 'number' | 'category' | 'boolean';
  nullable: boolean;
  min?: number;
  max?: number;
  step?: number;
  suffix?: string;
  options?: { value: string; label: string }[];
  description: string;
}

export const FEATURES: Feature[] = [
  { name: 'age', label: 'Age', kind: 'number', nullable: false, min: 15, max: 50, step: 1,
    suffix: 'yrs', description: 'Current age in years' },
  { name: 'height', label: 'Height', kind: 'number', nullable: true, min: 150, max: 210, step: 1,
    suffix: 'cm', description: 'Leave blank if unknown' },
  { name: 'foot', label: 'Preferred foot', kind: 'category', nullable: false,
    options: [{ value: 'right', label: 'Right' }, { value: 'left', label: 'Left' },
              { value: 'both', label: 'Both' }, { value: 'unknown', label: 'Unknown' }],
    description: 'Strong foot' },
  { name: 'contract_duration_days', label: 'Contract length', kind: 'number', nullable: true,
    min: 0, max: 4000, step: 1, suffix: 'days', description: 'Joined → contract end; blank if unknown' },
  { name: 'days_at_club', label: 'Days at club', kind: 'number', nullable: true,
    min: 0, max: 9000, step: 1, suffix: 'days', description: 'Time since joining current club' },
  { name: 'club_status', label: 'Club status', kind: 'category', nullable: false,
    options: [{ value: 'active', label: 'Has a club' }, { value: 'without_club', label: 'Without club' },
              { value: 'retired', label: 'Retired' }],
    description: 'Current employment' },
  { name: 'is_eu', label: 'EU citizen', kind: 'boolean', nullable: false, description: 'Holds EU citizenship' },
  { name: 'dual_nationality', label: 'Dual nationality', kind: 'boolean', nullable: false, description: 'Two citizenships' },
  { name: 'has_agent', label: 'Has an agent', kind: 'boolean', nullable: false, description: 'Represented by an agency' },
  { name: 'on_loan', label: 'On loan', kind: 'boolean', nullable: false, description: 'Currently loaned out' },
  { name: 'has_social_media', label: 'Social media', kind: 'boolean', nullable: false, description: 'Public social profile' },
  { name: 'has_kit_sponsor', label: 'Kit sponsor', kind: 'boolean', nullable: false, description: 'Personal boot/kit deal' },
];

export interface Preset { label: string; values: Record<string, FieldValue> }

export const PRESETS: Preset[] = [
  { label: 'Tall player (193 cm)', values: { age: 28, height: 193, foot: 'right', contract_duration_days: 1095,
      days_at_club: 700, club_status: 'active', is_eu: true, dual_nationality: false, has_agent: true,
      on_loan: false, has_social_media: false, has_kit_sponsor: false } },
  { label: 'Left-footed youngster', values: { age: 20, height: 174, foot: 'left', contract_duration_days: 1460,
      days_at_club: 150, club_status: 'active', is_eu: false, dual_nationality: true, has_agent: true,
      on_loan: true, has_social_media: true, has_kit_sponsor: true } },
  { label: 'Veteran centre-back', values: { age: 33, height: 189, foot: 'right', contract_duration_days: 730,
      days_at_club: 1800, club_status: 'active', is_eu: true, dual_nationality: false, has_agent: true,
      on_loan: false, has_social_media: true, has_kit_sponsor: false } },
];
