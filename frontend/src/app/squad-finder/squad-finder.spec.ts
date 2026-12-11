import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { SquadFinder } from './squad-finder';
import { ScoutPlayer } from '../scouting.service';

const player = (over: Partial<ScoutPlayer>): ScoutPlayer => ({
  id: 1, name: 'Test', age: 24, height: 180, foot: 'left', group: 'Defender', position: 'Left-Back',
  status: 'active', club_id: 5, club: 'Test FC', contract_expires: '2026-01-31', months_left: 4.5,
  free_since: null, on_loan: false, nationality: 'Spain', second_nationality: null, is_eu: true,
  agent: null, profile_url: 'https://www.transfermarkt.com/test/profil/spieler/1', ...over
});

describe('SquadFinder', () => {
  let http: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [SquadFinder],
      providers: [provideHttpClient(), provideHttpClientTesting()]
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
  });

  it('loads scouting metadata on start', () => {
    const finder = TestBed.createComponent(SquadFinder).componentInstance;
    http.expectOne('/api/scouting/meta').flush({ snapshot_date: '2025-09-15', clubs: 3, free_agents: 2, positions: {} });
    expect(finder.meta?.snapshot_date).toBe('2025-09-15');
    expect(finder.offline).toBe(false);
  });

  it('turns a squad gap into a market search that excludes the own club', () => {
    const finder = TestBed.createComponent(SquadFinder).componentInstance;
    http.expectOne('/api/scouting/meta').flush({});
    finder.squad = { club: { id: 42, name: 'Test FC' } } as never;
    finder.fixGap({ severity: 'medium', title: 'No cover at Left-Back', detail: '', query: { group: 'Defender', position: 'Left-Back' } });
    const req = http.expectOne(r => r.url === '/api/scouting/market');
    expect(req.request.params.get('position')).toBe('Left-Back');
    expect(req.request.params.get('exclude_club_id')).toBe('42');
    expect(req.request.params.has('eu_only')).toBe(false);
    req.flush({ snapshot_date: '2025-09-15', total: 1, players: [player({})] });
    expect(finder.market.length).toBe(1);
    expect(finder.marketTitle).toContain('No cover at Left-Back');
  });

  it('describes availability and contract urgency', () => {
    const finder = TestBed.createComponent(SquadFinder).componentInstance;
    expect(finder.availabilityText(player({ status: 'free', free_since: '2025-07-01' }))).toBe('Free since 2025-07-01');
    expect(finder.contractClass(player({ status: 'free' }))).toBe('free');
    expect(finder.contractClass(player({ months_left: 4 }))).toBe('soon');
    expect(finder.contractClass(player({ months_left: 10 }))).toBe('year');
    expect(finder.fill({ count: 1, target: 2 })).toBe(50);
  });

  it('places the squad on the pitch and flags empty key positions', () => {
    const finder = TestBed.createComponent(SquadFinder).componentInstance;
    finder.squad = { club: { id: 1, name: 'X' }, players: [
      player({ id: 1, position: 'Centre-Back' }), player({ id: 2, position: 'Centre-Back' }),
      player({ id: 3, position: 'Defender' })
    ] } as never;
    const spots = finder.pitchSpots();
    expect(spots.find(s => s.short === 'CB')?.count).toBe(2);
    expect(spots.find(s => s.short === 'GK')?.empty).toBe(true);
    expect(spots.some(s => s.short === 'LW')).toBe(false);  // optional and empty: not drawn
    expect(finder.unplaced()).toBe(1);
  });
});
