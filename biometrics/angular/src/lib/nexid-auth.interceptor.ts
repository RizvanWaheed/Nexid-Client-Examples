import { HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { from, switchMap } from 'rxjs';
import { NEXID_BIOMETRICS_CONFIG } from './nexid-biometrics.config';

/** Adds the bearer token to requests for the Nexid gateway only (never to other origins). */
export const nexidAuthInterceptor: HttpInterceptorFn = (req, next) => {
  const config = inject(NEXID_BIOMETRICS_CONFIG);
  if (!req.url.startsWith(config.baseUrl)) return next(req);
  return from(Promise.resolve(config.accessToken())).pipe(
    switchMap(token => next(token ? req.clone({ setHeaders: { Authorization: `Bearer ${token}` } }) : req)),
  );
};
