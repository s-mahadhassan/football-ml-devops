import { ChangeDetectorRef, Component, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import {
  Availability, ClubHit, Gap, MarketQuery, Replacements, ScoutingMeta, ScoutingService, ScoutPlayer, Squad
} from '../scouting.service';
import { AuthService } from '../auth.service';

/** Where each detailed position sits on a 105 x 68 pitch (own goal on the left). */
const PITCH_SPOTS: { position: string; short: string; x: number; y: number; key: boolean }[] = [
  { position: 'Goalkeeper', short: 'GK', x: 6, y: 34, key: true },
  { position: 'Sweeper', short: 'SW', x: 15, y: 34, key: false },
  { position: 'Centre-Back', short: 'CB', x: 23, y: 34, key: true },
  { position: 'Left-Back', short: 'LB', x: 28, y: 10, key: true },
  { position: 'Right-Back', short: 'RB', x: 28, y: 58, key: true },
  { position: 'Defensive Midfield', short: 'DM', x: 40, y: 34, key: false },
  { position: 'Central Midfield', short: 'CM', x: 52, y: 34, key: true },
  { position: 'Left Midfield', short: 'LM', x: 54, y: 12, key: false },
  { position: 'Right Midfield', short: 'RM', x: 54, y: 56, key: false },
  { position: 'Attacking Midfield', short: 'AM', x: 66, y: 34, key: false },
  { position: 'Left Winger', short: 'LW', x: 79, y: 13, key: false },
  { position: 'Right Winger', short: 'RW', x: 79, y: 55, key: false },
  { position: 'Second Striker', short: 'SS', x: 84, y: 34, key: false },
  { position: 'Centre-Forward', short: 'CF', x: 95, y: 34, key: true }
];

const EMPTY_FILTERS: MarketQuery = {
  availability: 'any', group: null, position: null, foot: null,
  min_age: null, max_age: null, min_height: null, eu_only: false, limit: 25
};

/** Squad Gap & Free-Agent Finder: practical scouting help for clubs without a scouting department. */
@Component({
  selector: 'app-squad-finder',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './squad-finder.html',
  styleUrls: ['../app.css', './squad-finder.css']
})
export class SquadFinder {
  private api = inject(ScoutingService);
  private cdr = inject(ChangeDetectorRef);
  readonly auth = inject(AuthService);
  /** Player ids added to the signed-in user's shortlist in this session. */
  shortlisted = new Set<number>();

  readonly availabilityOptions: { value: Availability; label: string }[] = [
    { value: 'any', label: 'Free or contract ends within 12 months' },
    { value: 'free', label: 'Free agents only (no transfer fee)' },
    { value: 'expiring_6m', label: 'Contract ends within 6 months' },
    { value: 'expiring_12m', label: 'Contract ends within 12 months' }
  ];
  readonly groups = ['Goalkeeper', 'Defender', 'Midfield', 'Attack'];

  meta: ScoutingMeta | null = null;
  offline = false;

  clubQuery = '';
  clubs: ClubHit[] = [];
  searching = false;
  squad: Squad | null = null;
  loadingSquad = false;

  filters: MarketQuery = { ...EMPTY_FILTERS };
  market: ScoutPlayer[] = [];
  marketTotal = 0;
  marketTitle = '';
  replacementsFor: Replacements | null = null;
  loadingMarket = false;
  searched = false;
  error = '';

  constructor() {
    this.api.meta().subscribe({
      next: m => { this.meta = m; this.cdr.markForCheck(); },
      error: () => { this.offline = true; this.cdr.markForCheck(); }
    });
  }

  /** Save a player to the signed-in user's transfer shortlist (stored by the PHP backend). */
  shortlist(p: ScoutPlayer): void {
    this.auth.addToShortlist({ player_id: p.id, player_name: p.name, club: p.club, position: p.position }).subscribe({
      next: () => { this.shortlisted.add(p.id); this.cdr.markForCheck(); },
      error: err => {
        if (err.status === 409) this.shortlisted.add(p.id);
        else this.error = err.error?.error || 'Could not save to shortlist';
        this.cdr.markForCheck();
      }
    });
  }

  positions(): string[] {
    const group = this.filters.group;
    if (!group) return [];
    return (this.meta?.positions?.[group] ?? []).filter(p => p !== group);
  }

  private searchTimer: ReturnType<typeof setTimeout> | undefined;
  private searchSeq = 0;

  /** Debounced as-you-type club search; stale responses are ignored. */
  findClubs(): void {
    clearTimeout(this.searchTimer);
    const q = this.clubQuery.trim();
    if (q.length < 2 || this.squad?.club.name === q) { this.clubs = []; return; }
    this.searching = true;
    const seq = ++this.searchSeq;
    this.searchTimer = setTimeout(() => this.api.searchClubs(q).subscribe({
      next: r => {
        if (seq !== this.searchSeq) return;
        this.clubs = r.clubs; this.searching = false; this.cdr.markForCheck();
      },
      error: e => this.fail(e)
    }), 250);
  }

  openClub(club: ClubHit): void {
    this.loadingSquad = true;
    this.clubs = [];
    this.clubQuery = club.name;
    this.api.squad(club.id).subscribe({
      next: s => {
        this.squad = s;
        this.loadingSquad = false;
        this.filters = { ...EMPTY_FILTERS, exclude_club_id: s.club.id };
        this.market = [];
        this.searched = false;
        this.replacementsFor = null;
        this.cdr.markForCheck();
      },
      error: e => this.fail(e)
    });
  }

  clearClub(): void {
    this.squad = null;
    this.clubQuery = '';
    this.filters = { ...EMPTY_FILTERS };
  }

  /** Fill the market filters from a detected gap and search straight away. */
  fixGap(gap: Gap): void {
    if (!gap.query) return;
    this.filters = { ...EMPTY_FILTERS, exclude_club_id: this.squad?.club.id ?? null, ...gap.query };
    this.searchMarket(`Options for: ${gap.title}`);
    this.scrollToMarket();
  }

  searchMarket(title = 'Available players'): void {
    const known = this.positions();  // drop a position left over from another group
    if (this.filters.position && known.length && !known.includes(this.filters.position)) {
      this.filters.position = null;
    }
    this.loadingMarket = true;
    this.replacementsFor = null;
    this.error = '';
    this.api.market(this.filters).subscribe({
      next: r => {
        this.market = r.players;
        this.marketTotal = r.total;
        this.marketTitle = title;
        this.loadingMarket = false;
        this.searched = true;
        this.cdr.markForCheck();
      },
      error: e => this.fail(e)
    });
  }

  findReplacement(player: ScoutPlayer): void {
    this.loadingMarket = true;
    this.error = '';
    this.api.replacements(player.id, this.filters.availability ?? 'any').subscribe({
      next: r => {
        this.replacementsFor = r;
        this.market = r.players;
        this.marketTotal = r.players.length;
        this.marketTitle = `Replacements for ${r.target.name} (${r.target.position}, ${r.basis})`;
        this.loadingMarket = false;
        this.searched = true;
        this.cdr.markForCheck();
      },
      error: e => this.fail(e)
    });
    this.scrollToMarket();
  }

  resetFilters(): void {
    this.filters = { ...EMPTY_FILTERS, exclude_club_id: this.squad?.club.id ?? null };
  }

  availabilityText(p: ScoutPlayer): string {
    if (p.status === 'free') return p.free_since ? `Free since ${p.free_since}` : 'Free agent';
    if (!p.contract_expires) return 'Contract end unknown';
    return `Ends ${p.contract_expires}`;
  }

  contractClass(p: ScoutPlayer): string {
    if (p.status === 'free') return 'free';
    if (p.months_left !== null && p.months_left <= 6) return 'soon';
    if (p.months_left !== null && p.months_left <= 12) return 'year';
    return '';
  }

  /** Squad drawn on a pitch: one marker per detailed position with its player count. */
  pitchSpots(): { position: string; short: string; x: number; y: number; count: number; empty: boolean; group: string }[] {
    const players = this.squad?.players ?? [];
    return PITCH_SPOTS
      .map(s => {
        const here = players.filter(p => p.position === s.position);
        const group = s.short === 'GK' ? 'Goalkeeper' : s.x < 34 ? 'Defender' : s.x < 72 ? 'Midfield' : 'Attack';
        return { ...s, count: here.length, empty: here.length === 0 && s.key, group };
      })
      .filter(s => s.count > 0 || s.empty);
  }

  /** Players listed only by group (e.g. "Defender") cannot be placed on the pitch. */
  unplaced(): number {
    const known = new Set(PITCH_SPOTS.map(s => s.position));
    return (this.squad?.players ?? []).filter(p => !known.has(p.position)).length;
  }

  fill(g: { count: number; target: number }): number {
    return Math.min(100, Math.round((g.count / Math.max(g.target, 1)) * 100));
  }

  private scrollToMarket(): void {
    setTimeout(() => document.getElementById('market-card')?.scrollIntoView({ behavior: 'smooth', block: 'start' }));
  }

  private fail(err: { status?: number; error?: { error?: string }; message?: string }): void {
    this.searching = this.loadingSquad = this.loadingMarket = false;
    this.error = err.status === 0 || err.status === 504
      ? 'The Flask API is not reachable. Start it locally or run docker compose up.'
      : `API error (${err.status}): ${err.error?.error ?? err.message}`;
    this.cdr.markForCheck();
  }
}
