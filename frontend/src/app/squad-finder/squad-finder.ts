import { ChangeDetectorRef, Component, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import {
  Availability, ClubHit, Gap, MarketQuery, Replacements, ScoutingMeta, ScoutingService, ScoutPlayer, Squad
} from '../scouting.service';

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
