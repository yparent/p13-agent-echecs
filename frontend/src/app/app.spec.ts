import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { importProvidersFrom } from '@angular/core';
import { ComponentFixture, TestBed, fakeAsync, tick } from '@angular/core/testing';
import { NgxChessBoardModule } from 'ngx-chess-board';

import { AppComponent, fromBoardMove, numberMoves, toBoardMove } from './app.component';
import { Analysis, Evaluation } from './models';
import { formatEvaluation, frenchSan, whiteShare } from './notation';

const URL = '/api/v1/agent/analyze';
const ANALYSIS: Analysis = {
  fen: '',
  question: '',
  opening: { eco: 'C60', name: 'Ruy Lopez', french_name: 'Partie espagnole' },
  in_theory: true,
  theory_source: 'repertoire_local',
  theory_moves: [{ san: 'Nf6', uci: 'g8f6', games: null }],
  reference_games: [],
  evaluation: null,
  knowledge: [],
  videos: [],
  video_search_url: null,
  answer: 'Le fou attaque le cavalier.',
  answer_source: 'template',
  warnings: [],
};
const evaluation = (centipawns: number | null, mate_in: number | null = null) =>
  ({ centipawns, mate_in, game_over: null }) as Evaluation;

describe('notation', () => {
  it('traduit les pièces en français', () => {
    expect(frenchSan('Nxf3')).toBe('Cxf3');
    expect(frenchSan('e8=Q+')).toBe('e8=D+');
    expect(frenchSan('O-O')).toBe('O-O');
  });

  it("met en forme l'évaluation", () => {
    expect(formatEvaluation(evaluation(42))).toBe('+0.4');
    expect(formatEvaluation(evaluation(-120))).toBe('-1.2');
    expect(formatEvaluation(evaluation(null, -3))).toBe('Mat en 3');
    expect(whiteShare(evaluation(0))).toBe(50);
    expect(whiteShare(evaluation(null, -3))).toBe(3);
  });

  it('numérote les coups', () => {
    expect(numberMoves(['e4', 'e5', 'Nf3'])).toEqual(['1. e4 e5', '2. Cf3']);
  });

  it('convertit les promotions', () => {
    expect(toBoardMove('e7e8n')).toBe('e7e84');
    expect(fromBoardMove('e7e84')).toEqual({ from: 'e7', to: 'e8', promotion: 'n' });
  });
});

describe('AppComponent', () => {
  let fixture: ComponentFixture<AppComponent>;
  let app: AppComponent;
  let http: HttpTestingController;
  const text = () => (fixture.nativeElement as HTMLElement).textContent!;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        importProvidersFrom(NgxChessBoardModule.forRoot()),
      ],
    });
    fixture = TestBed.createComponent(AppComponent);
    app = fixture.componentInstance;
    http = TestBed.inject(HttpTestingController);
    fixture.detectChanges();
  });

  afterEach(() => http.verify());

  it("envoie une seule requête, avec la FEN et l'historique", fakeAsync(() => {
    app.playLine(['e2e4', 'e7e5', 'g1f3', 'b8c6', 'f1b5']);
    tick(500);
    const request = http.expectOne(URL).request;
    expect(request.body.fen).toBe(
      'r1bqkbnr/pppp1ppp/2n5/1B2p3/4P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3',
    );
    expect(request.body.moves).toEqual(['e2e4', 'e7e5', 'g1f3', 'b8c6', 'f1b5']);
    tick(90_000);
  }));

  it('annule la requête précédente quand un autre coup est joué', fakeAsync(() => {
    app.play('e2e4');
    tick(500);
    const first = http.expectOne(URL);
    app.play('e7e5');
    tick(500);
    expect(first.cancelled).toBeTrue();
    http.expectOne(URL).flush(ANALYSIS);
    fixture.detectChanges();
    expect(text()).toContain('Partie espagnole');
    expect(text()).toContain('Cf6');
  }));

  it('annule un coup et revient à la position précédente', fakeAsync(() => {
    app.play('e2e4');
    const afterE4 = app.fen();
    app.play('e7e5');
    app.undo();
    expect(app.fen()).toBe(afterE4);
    tick(500);
    http.expectOne(URL).flush(ANALYSIS);
  }));

  it("affiche un message clair quand l'API est arrêtée", fakeAsync(() => {
    app.play('e2e4');
    tick(500);
    http.expectOne(URL).flush('', { status: 502, statusText: 'Bad Gateway' });
    fixture.detectChanges();
    expect(text()).toContain("L'entraîneur ne répond pas");
    expect(app.loading()).toBeFalse();
  }));

  it("n'appelle pas l'API pour la position de départ", fakeAsync(() => {
    app.playLine([]);
    tick(500);
    expect(app.analysis()).toBeNull();
  }));
});
