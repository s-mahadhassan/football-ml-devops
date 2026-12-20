import { TestBed } from '@angular/core/testing';
import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { Account } from './account';
import { authInterceptor } from '../auth.service';

describe('Account', () => {
  let http: HttpTestingController;

  beforeEach(async () => {
    localStorage.clear();
    await TestBed.configureTestingModule({
      imports: [Account],
      providers: [provideHttpClient(withInterceptors([authInterceptor])), provideHttpClientTesting()]
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
  });

  it('shows the sign-in form when signed out', async () => {
    const fixture = TestBed.createComponent(Account);
    await fixture.whenStable();
    expect((fixture.nativeElement as HTMLElement).querySelector('#auth-form')).toBeTruthy();
  });

  it('logs in against the PHP API and attaches the bearer token afterwards', () => {
    const account = TestBed.createComponent(Account).componentInstance;
    account.email = 'coach@example.com';
    account.password = 'secret123';
    account.submit();

    const login = http.expectOne('/api/auth/login');
    expect(login.request.method).toBe('POST');
    expect(login.request.body).toEqual({ email: 'coach@example.com', password: 'secret123' });
    const token = 'a'.repeat(64);
    login.flush({ token, user: { id: 1, name: 'Coach', email: 'coach@example.com', created_at: '' } });

    expect(account.auth.user()?.name).toBe('Coach');
    expect(localStorage.getItem('football.token')).toBe(token);

    account.refresh();
    const history = http.expectOne('/api/predictions');
    expect(history.request.headers.get('Authorization')).toBe(`Bearer ${token}`);
    history.flush({ predictions: [] });
    http.expectOne('/api/shortlist').flush({ shortlist: [] });
  });

  it('shows validation errors returned by the backend', () => {
    const account = TestBed.createComponent(Account).componentInstance;
    account.mode = 'register';
    account.submit();
    http.expectOne('/api/auth/register').flush(
      { error: 'Invalid registration data', fields: { email: 'A valid email address is required' } },
      { status: 422, statusText: 'Unprocessable' }
    );
    expect(account.error).toContain('valid email');
  });
});
