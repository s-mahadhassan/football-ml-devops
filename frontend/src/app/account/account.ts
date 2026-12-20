import { ChangeDetectorRef, Component, effect, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { AuthService, SavedPrediction, ShortlistEntry } from '../auth.service';

/** Sign in / register, then see saved predictions and the transfer shortlist (PHP backend). */
@Component({
  selector: 'app-account',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './account.html',
  styleUrls: ['../app.css', './account.css']
})
export class Account {
  readonly auth = inject(AuthService);
  private cdr = inject(ChangeDetectorRef);

  mode: 'login' | 'register' = 'login';
  name = '';
  email = '';
  password = '';
  busy = false;
  error = '';

  predictions: SavedPrediction[] = [];
  shortlist: ShortlistEntry[] = [];

  constructor() {
    effect(() => { if (this.auth.user()) this.refresh(); });
  }

  submit(): void {
    this.error = '';
    this.busy = true;
    const call = this.mode === 'login'
      ? this.auth.login(this.email, this.password)
      : this.auth.register(this.name, this.email, this.password);
    call.subscribe({
      next: () => { this.busy = false; this.password = ''; this.cdr.markForCheck(); },
      error: err => {
        this.busy = false;
        const fields = err.error?.fields ? Object.values(err.error.fields).join(' ') : '';
        this.error = `${err.error?.error || err.message || 'Request failed'}${fields ? ': ' + fields : ''}`;
        this.cdr.markForCheck();
      }
    });
  }

  refresh(): void {
    this.auth.predictions().subscribe(r => { this.predictions = r.predictions; this.cdr.markForCheck(); });
    this.auth.shortlist().subscribe(r => { this.shortlist = r.shortlist; this.cdr.markForCheck(); });
  }

  remove(entry: ShortlistEntry): void {
    this.auth.removeFromShortlist(entry.id).subscribe(() => {
      this.shortlist = this.shortlist.filter(s => s.id !== entry.id);
      this.cdr.markForCheck();
    });
  }

  summary(input: Record<string, unknown>): string {
    return `age ${input['age'] ?? '?'}, ${input['height'] ?? '?'} cm, ${input['foot'] ?? '?'} foot`;
  }
}
