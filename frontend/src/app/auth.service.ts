import { Injectable, inject, signal } from '@angular/core';
import { HttpClient, HttpInterceptorFn } from '@angular/common/http';
import { Observable, tap } from 'rxjs';

export interface User { id: number; name: string; email: string; created_at: string; }
export interface AuthResult { user: User; token: string; }

export interface SavedPrediction {
  id: number;
  input: Record<string, unknown>;
  predicted_class: string;
  confidence: number;
  model_version: string;
  created_at: string;
}

export interface ShortlistEntry {
  id: number;
  player_id: number;
  player_name: string;
  club: string | null;
  position: string | null;
  note: string | null;
  created_at: string;
}

const TOKEN_KEY = 'football.token';

/** Sessions, prediction history and shortlist, all served by the PHP backend (/api). */
@Injectable({ providedIn: 'root' })
export class AuthService {
  private http = inject(HttpClient);

  readonly user = signal<User | null>(null);
  token: string | null = readToken();

  constructor() {
    if (this.token) {
      this.http.get<{ user: User }>('/api/auth/me').subscribe({
        next: r => this.user.set(r.user),
        error: () => this.clear()
      });
    }
  }

  register(name: string, email: string, password: string): Observable<AuthResult> {
    return this.http.post<AuthResult>('/api/auth/register', { name, email, password }).pipe(tap(r => this.store(r)));
  }

  login(email: string, password: string): Observable<AuthResult> {
    return this.http.post<AuthResult>('/api/auth/login', { email, password }).pipe(tap(r => this.store(r)));
  }

  logout(): void {
    this.http.post('/api/auth/logout', {}).subscribe({ complete: () => this.clear(), error: () => this.clear() });
  }

  predictions(): Observable<{ predictions: SavedPrediction[] }> {
    return this.http.get<{ predictions: SavedPrediction[] }>('/api/predictions');
  }

  shortlist(): Observable<{ shortlist: ShortlistEntry[] }> {
    return this.http.get<{ shortlist: ShortlistEntry[] }>('/api/shortlist');
  }

  addToShortlist(entry: { player_id: number; player_name: string; club: string | null; position: string; note?: string }): Observable<ShortlistEntry> {
    return this.http.post<ShortlistEntry>('/api/shortlist', entry);
  }

  removeFromShortlist(id: number): Observable<void> {
    return this.http.delete<void>(`/api/shortlist/${id}`);
  }

  private store(r: AuthResult): void {
    this.token = r.token;
    this.user.set(r.user);
    try { localStorage.setItem(TOKEN_KEY, r.token); } catch { /* storage unavailable */ }
  }

  private clear(): void {
    this.token = null;
    this.user.set(null);
    try { localStorage.removeItem(TOKEN_KEY); } catch { /* storage unavailable */ }
  }
}

function readToken(): string | null {
  try { return localStorage.getItem(TOKEN_KEY); } catch { return null; }
}

/** Adds the Bearer token to every PHP API call. */
export const authInterceptor: HttpInterceptorFn = (req, next) => {
  const token = readToken();
  if (token && req.url.startsWith('/api/')) {
    req = req.clone({ setHeaders: { Authorization: `Bearer ${token}` } });
  }
  return next(req);
};
