import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { App } from './app';
import { FEATURES, PRESETS } from './feature-schema';

describe('App', () => {
  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [App],
      providers: [provideHttpClient()]
    }).compileComponents();
  });

  it('should create the app', () => {
    const app = TestBed.createComponent(App).componentInstance;
    expect(app).toBeTruthy();
  });

  it('should render the dashboard title', async () => {
    const fixture = TestBed.createComponent(App);
    await fixture.whenStable();
    const compiled = fixture.nativeElement as HTMLElement;
    expect(compiled.querySelector('h1')?.textContent).toContain('Player Position Intelligence');
  });

  it('should expose all 12 model inputs and fill them from a preset', () => {
    const app = TestBed.createComponent(App).componentInstance;
    expect(app.fields.length).toBe(12);
    for (const preset of PRESETS) {
      expect(Object.keys(preset.values).sort()).toEqual(FEATURES.map(f => f.name).sort());
    }
    expect(app.values['foot']).toBeDefined();
  });

  it('should format values for explanations', () => {
    const app = TestBed.createComponent(App).componentInstance;
    expect(app.show(true)).toBe('Yes');
    expect(app.show(null)).toBe('unknown');
    expect(app.show('without_club')).toBe('without club');
  });
});
