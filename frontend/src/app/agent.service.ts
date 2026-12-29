import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, TimeoutError, catchError, throwError, timeout } from 'rxjs';

import { Analysis, AnalyzeRequest } from './models';

const TIMEOUT_MS = 90_000;

/** Seul point de contact avec l'API. Les erreurs sont traduites en phrases pour l'utilisateur. */
@Injectable({ providedIn: 'root' })
export class AgentService {
  private readonly http = inject(HttpClient);

  analyze(request: AnalyzeRequest): Observable<Analysis> {
    return this.http.post<Analysis>('/api/v1/agent/analyze', request).pipe(
      timeout(TIMEOUT_MS),
      catchError((error: unknown) => throwError(() => new Error(describe(error)))),
    );
  }
}

function describe(error: unknown): string {
  if (error instanceof TimeoutError) return "L'analyse prend trop de temps. Réessaie.";
  if (error instanceof HttpErrorResponse) {
    const detail = error.error?.detail;
    if (typeof detail === 'string') return detail;
    if ([0, 502, 503, 504].includes(error.status)) {
      return "L'entraîneur ne répond pas. Vérifie que l'API est démarrée, puis réessaie.";
    }
  }
  return "L'analyse a échoué. Réessaie.";
}
