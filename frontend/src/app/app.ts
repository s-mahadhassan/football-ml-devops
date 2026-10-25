import { Component, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { FEATURES, Feature } from './feature-schema';
import { PredictionService, PredictionResponse } from './prediction.service';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './app.html',
  styleUrl: './app.css'
})
export class App {
  readonly fields = FEATURES;
  readonly deployedStatic = !['localhost', '127.0.0.1'].includes(window.location.hostname);

  values: Record<string, number | null> = {};
  loading = false;
  error = '';
  result: PredictionResponse | null = null;

  private api = inject(PredictionService);

  constructor() {
    this.populateDefaults();
  }

  populateDefaults(): void {
    for (const field of this.fields) {
      this.values[field.name] = field.defaultValue;
    }
  }

  loadPreset(age: number, height: number, days: number): void {
    this.values['age'] = age;
    this.values['height'] = height;
    this.values['contract_duration_days'] = days;
    this.error = '';
    this.result = null;
  }

  submit(): void {
    this.error = '';
    this.result = null;

    if (this.deployedStatic) {
      this.error = 'Static GitHub Pages Demonstration — Local Flask backend required for live inference.';
      return;
    }

    const payload: Record<string, number> = {};
    for (const field of this.fields) {
      const val = this.values[field.name];
      if (val === null || val === undefined || isNaN(Number(val))) {
        this.error = `Please enter a valid numeric value for ${field.label}`;
        return;
      }
      const num = Number(val);
      if (field.min !== undefined && num < field.min) {
        this.error = `${field.label} must be at least ${field.min}`;
        return;
      }
      if (field.max !== undefined && num > field.max) {
        this.error = `${field.label} cannot exceed ${field.max}`;
        return;
      }
      payload[field.name] = num;
    }

    this.loading = true;
    this.api.predict(payload).subscribe({
      next: (res) => {
        this.result = res;
        this.loading = false;
      },
      error: (err) => {
        this.loading = false;
        const detail = err.error?.error || err.error?.detail || err.message || 'Connection failed';
        this.error = `API Error (${err.status || 'Offline'}): ${detail}. Ensure Flask backend is running on http://127.0.0.1:5000`;
      }
    });
  }

  getProbabilityList(): { label: string; prob: number; percentage: number }[] {
    if (!this.result) return [];
    if (this.result.class_probabilities) {
      return Object.entries(this.result.class_probabilities).map(([label, prob]) => ({
        label,
        prob,
        percentage: Math.round(prob * 100)
      }));
    }
    if (this.result.probabilities) {
      const classNames = ['Attack', 'Defender', 'Goalkeeper', 'Midfield'];
      return this.result.probabilities.map((prob, idx) => ({
        label: classNames[idx] || `Class ${idx}`,
        prob,
        percentage: Math.round(prob * 100)
      }));
    }
    return [];
  }
}
