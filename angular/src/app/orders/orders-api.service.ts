import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, catchError, map, of } from 'rxjs';
import { SessionEndedError } from '../auth/session-ended-error';
import { AppSettingsService } from '../config/app-settings.service';
import { ApiResult } from './api-result';

/** Calls the Orders API of examples/ (any of the five implementations). The interceptor adds the token. */
@Injectable({ providedIn: 'root' })
export class OrdersApiService {
  private readonly http = inject(HttpClient);
  private readonly settings = inject(AppSettingsService);

  call(path: string, method: 'GET' | 'POST' = 'GET'): Observable<ApiResult> {
    return this.http
      .request(method, this.settings.value.apiUrl + path, { observe: 'response', responseType: 'text' })
      .pipe(
        map(response => ({ method, path, status: response.status, body: response.body ?? '' })),
        catchError((error: unknown) => of(this.failure(method, path, error))),
      );
  }

  private failure(method: string, path: string, error: unknown): ApiResult {
    if (error instanceof SessionEndedError) return { method, path, status: 0, body: `Session ended: ${error.message}` };
    if (error instanceof HttpErrorResponse) {
      const body =
        error.status === 0
          ? `API unreachable. Is it running, and does it allow CORS from ${location.origin}?`
          : typeof error.error === 'string'
            ? error.error
            : error.message;
      return { method, path, status: error.status, body };
    }
    return { method, path, status: 0, body: error instanceof Error ? error.message : String(error) };
  }
}
