export type Feature = {
  name: string;
  label: string;
  kind: 'number' | 'category';
  required: boolean;
  min?: number;
  max?: number;
  step?: number;
  placeholder?: string;
  description?: string;
  defaultValue: number;
};

export const FEATURES: Feature[] = [
  {
    name: 'age',
    label: 'Player Age',
    kind: 'number',
    required: true,
    min: 15,
    max: 55,
    step: 1,
    placeholder: 'e.g. 26',
    description: 'Age in years',
    defaultValue: 26
  },
  {
    name: 'height',
    label: 'Player Height (cm)',
    kind: 'number',
    required: true,
    min: 150,
    max: 220,
    step: 0.5,
    placeholder: 'e.g. 188.0',
    description: 'Physical height in centimeters',
    defaultValue: 188.0
  },
  {
    name: 'contract_duration_days',
    label: 'Contract Duration (Days)',
    kind: 'number',
    required: true,
    min: 1,
    max: 5000,
    step: 1,
    placeholder: 'e.g. 730',
    description: 'Total duration of player contract (e.g. 730 = 2 years)',
    defaultValue: 730
  }
];
