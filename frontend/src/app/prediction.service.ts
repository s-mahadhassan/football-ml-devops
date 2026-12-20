import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { FieldValue } from './feature-schema';

export interface Contribution {
  feature: string;
  label: string;
  value: FieldValue;
  typical_value: FieldValue;
  contribution: number;
}

export interface SimilarPlayer {
  name: string;
  club: string;
  position: string;
  detailed_position: string;
  age: number;
  height: number;
  foot: string;
  distance: number;
}

export interface PredictionResponse {
  prediction: string;
  predicted_class: string;
  confidence: number;
  class_probabilities: Record<string, number>;
  explanation: Contribution[];
  similar_players: SimilarPlayer[];
  warnings: string[];
  model: string;
  model_version: string;
  task: string;
  disclaimer?: string;
  /** Added by the PHP backend: stored in the user's history when signed in. */
  saved?: boolean;
  prediction_id?: number;
  served_by?: string;
}

export interface ScoreSet {
  accuracy: number;
  balanced_accuracy: number;
  macro_precision: number;
  macro_recall: number;
  macro_f1: number;
  roc_auc_ovr_macro: number;
}

export interface ModelReport {
  model_version: string;
  trained_at: string;
  selected_model: string;
  data: { rows: number; train_rows: number; test_rows: number };
  comparison: Record<string, { cv_accuracy: number; cv_macro_f1: number; cv_macro_f1_std: number }>;
  test: ScoreSet;
  baseline_test: Record<string, ScoreSet>;
  per_class: Record<string, { precision: number; recall: number; 'f1-score': number; support: number }>;
}

@Injectable({ providedIn: 'root' })
export class PredictionService {
  private http = inject(HttpClient);

  predict(payload: Record<string, FieldValue>): Observable<PredictionResponse> {
    return this.http.post<PredictionResponse>('/api/predict', payload);
  }

  /** Static JSON written by the training script; works on GitHub Pages too (relative URL). */
  modelReport(): Observable<ModelReport> {
    return this.http.get<ModelReport>('model-report.json');
  }
}
