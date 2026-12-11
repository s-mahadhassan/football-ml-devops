import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';

export type Availability = 'free' | 'expiring_6m' | 'expiring_12m' | 'any';

export interface ScoutPlayer {
  id: number;
  name: string;
  age: number;
  height: number | null;
  foot: string | null;
  group: string;
  position: string;
  status: 'active' | 'free';
  club_id: number | null;
  club: string | null;
  contract_expires: string | null;
  months_left: number | null;
  free_since: string | null;
  on_loan: boolean;
  nationality: string | null;
  second_nationality: string | null;
  is_eu: boolean;
  agent: string | null;
  profile_url: string;
  match?: number;
}

export interface MarketQuery {
  availability?: Availability;
  group?: string | null;
  position?: string | null;
  foot?: string | null;
  min_age?: number | null;
  max_age?: number | null;
  min_height?: number | null;
  eu_only?: boolean;
  exclude_club_id?: number | null;
  limit?: number;
}

export interface Gap {
  severity: 'high' | 'medium' | 'low';
  title: string;
  detail: string;
  query: MarketQuery | null;
}

export interface GroupSummary {
  group: string;
  count: number;
  target: number;
  average_age: number | null;
  veterans: number;
  under_23: number;
  left_footed: number;
  expiring_6m: number;
  expiring_12m: number;
}

export interface Squad {
  club: { id: number; name: string };
  snapshot_date: string;
  listed_players: number;
  small_listing: boolean;
  average_age: number;
  expiring_6m: number;
  expiring_12m: number;
  groups: GroupSummary[];
  gaps: Gap[];
  players: ScoutPlayer[];
}

export interface ClubHit { id: number; name: string; players: number; nationalities: string[]; }

export interface ScoutingMeta {
  snapshot_date: string;
  players: number;
  free_agents: number;
  clubs: number;
  groups: string[];
  positions: Record<string, string[]>;
  availability: Record<Availability, string>;
}

export interface MarketResult { snapshot_date: string; total: number; players: ScoutPlayer[]; }
export interface Replacements { snapshot_date: string; target: ScoutPlayer; basis: string; players: ScoutPlayer[]; }

@Injectable({ providedIn: 'root' })
export class ScoutingService {
  private http = inject(HttpClient);
  private base = '/api/scouting';

  meta(): Observable<ScoutingMeta> {
    return this.http.get<ScoutingMeta>(`${this.base}/meta`);
  }

  searchClubs(q: string): Observable<{ clubs: ClubHit[] }> {
    return this.http.get<{ clubs: ClubHit[] }>(`${this.base}/clubs`, { params: { q } });
  }

  squad(clubId: number): Observable<Squad> {
    return this.http.get<Squad>(`${this.base}/clubs/${clubId}`);
  }

  market(query: MarketQuery): Observable<MarketResult> {
    let params = new HttpParams();
    for (const [key, value] of Object.entries(query)) {
      if (value !== null && value !== undefined && value !== '' && value !== false) {
        params = params.set(key, String(value));
      }
    }
    return this.http.get<MarketResult>(`${this.base}/market`, { params });
  }

  replacements(playerId: number, availability: Availability): Observable<Replacements> {
    return this.http.get<Replacements>(`${this.base}/players/${playerId}/replacements`, { params: { availability } });
  }
}
