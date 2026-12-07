import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { catchError, from, switchMap, throwError } from 'rxjs';
import { AppSettingsService } from '../config/app-settings.service';
import { AuthService } from './auth.service';

/**
 * Adds the access token to requests for the API (and only the API: never send it to another host). Before sending,
 * renews the token if it is about to expire. If the API still answers 401 (the token expired in flight, or the clocks
 * disagree), renews once and repeats the request. A second 401 is returned to the caller.
 */
export const authInterceptor: HttpInterceptorFn = (request, next) => {
  const settings = inject(AppSettingsService).value;
  if (!request.url.startsWith(settings.apiUrl + '/')) return next(request);
  const auth = inject(AuthService);
  const send = (token: string) => next(request.clone({ setHeaders: { Authorization: `Bearer ${token}` } }));

  return from(auth.accessToken()).pipe(
    switchMap(token =>
      send(token).pipe(
        catchError((error: unknown) => {
          if (!(error instanceof HttpErrorResponse) || error.status !== 401) return throwError(() => error);
          auth.log('api', `${request.method} ${request.url} → 401. Renewing once and repeating the request.`);
          return from(auth.renew('the API answered 401')).pipe(switchMap(user => send(user.access_token)));
        }),
      ),
    ),
  );
};
