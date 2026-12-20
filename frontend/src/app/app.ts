import { ChangeDetectorRef, Component, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { FEATURES, PRESETS, Feature, FieldValue, Preset } from './feature-schema';
import { ModelReport, PredictionResponse, PredictionService } from './prediction.service';
import { SquadFinder } from './squad-finder/squad-finder';
import { Account } from './account/account';
import { AuthService } from './auth.service';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [CommonModule, FormsModule, SquadFinder, Account],
  templateUrl: './app.html',
  styleUrl: './app.css'
})
export class App {
  readonly fields = FEATURES;
  readonly presets = PRESETS;
  readonly deployedStatic = !['localhost', '127.0.0.1'].includes(window.location.hostname);

  /** Squad Gap & Free-Agent Finder is the practical, user-facing tool; the predictor is the research model. */
  tab: 'squad' | 'predict' | 'account' = 'squad';
  values: Record<string, FieldValue> = {};
  loading = false;
  error = '';
  result: PredictionResponse | null = null;
  report: ModelReport | null = null;

  readonly auth = inject(AuthService);
  private api = inject(PredictionService);
  // Zoneless Angular: async HTTP callbacks must request a re-render explicitly.
  private cdr = inject(ChangeDetectorRef);

  constructor() {
    this.loadPreset(PRESETS[2]);
    this.api.modelReport().subscribe({ next: r => { this.report = r; this.cdr.markForCheck(); }, error: () => (this.report = null) });
  }

  loadPreset(preset: Preset): void {
    this.values = { ...preset.values };
    this.error = '';
    this.result = null;
  }

  submit(): void {
    this.error = '';
    this.result = null;
    if (this.deployedStatic) {
      this.error = 'Static GitHub Pages demo — run Flask + Angular locally (or docker compose up) for live predictions.';
      return;
    }
    const payload: Record<string, FieldValue> = {};
    for (const field of this.fields) {
      const problem = this.check(field, this.values[field.name]);
      if (problem) { this.error = problem; return; }
      const v = this.values[field.name];
      payload[field.name] = v === '' || v === undefined ? null
        : field.kind === 'number' && v !== null ? Number(v) : v;
    }
    this.loading = true;
    this.api.predict(payload).subscribe({
      next: res => { this.result = res; this.loading = false; this.cdr.markForCheck(); },
      error: err => {
        this.loading = false;
        const detail = err.error?.error || err.message || 'Connection failed';
        this.cdr.markForCheck();
        this.error = `API error (${err.status || 'offline'}): ${detail}. Is the PHP backend running?`;
      }
    });
  }

  private check(field: Feature, value: FieldValue): string {
    const empty = value === null || value === undefined || value === '';
    if (empty) return field.nullable ? '' : `${field.label} is required`;
    if (field.kind !== 'number') return '';
    const n = Number(value);
    if (!Number.isFinite(n)) return `${field.label} must be a number`;
    if ((field.min !== undefined && n < field.min) || (field.max !== undefined && n > field.max)) {
      return `${field.label} must be between ${field.min} and ${field.max}`;
    }
    return '';
  }

  probabilityList(): { label: string; pct: number }[] {
    if (!this.result) return [];
    return Object.entries(this.result.class_probabilities)
      .map(([label, p]) => ({ label, pct: Math.round(p * 1000) / 10 }))
      .sort((a, b) => b.pct - a.pct);
  }

  /** Bar width for an explanation row, relative to the largest contribution. */
  barWidth(contribution: number): number {
    const max = Math.max(...(this.result?.explanation ?? []).map(c => Math.abs(c.contribution)), 1e-6);
    return Math.round((Math.abs(contribution) / max) * 100);
  }

  show(value: FieldValue): string {
    if (value === null || value === undefined || value === '') return 'unknown';
    if (typeof value === 'boolean') return value ? 'Yes' : 'No';
    return String(value).replace('_', ' ');
  }

  comparisonRows(): { name: string; f1: number; acc: number; selected: boolean }[] {
    if (!this.report) return [];
    return Object.entries(this.report.comparison)
      .map(([name, r]) => ({ name, f1: r.cv_macro_f1, acc: r.cv_accuracy, selected: name === this.report!.selected_model }))
      .sort((a, b) => b.f1 - a.f1);
  }
}
