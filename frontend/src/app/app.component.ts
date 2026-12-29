import { Component, HostListener, ViewChild, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Chess } from 'chess.js';
import { NgxChessBoardComponent, NgxChessBoardModule, PieceIconInput } from 'ngx-chess-board';
import { Subject, catchError, debounceTime, map, of, switchMap, tap } from 'rxjs';

import { AgentPanelComponent } from './agent-panel/agent-panel.component';
import { AgentService } from './agent.service';
import { DEMO_LINES } from './lines';
import { Analysis, AnalyzeRequest } from './models';
import { frenchSan } from './notation';

const MOVE_DEBOUNCE_MS = 500;
const icon = (code: string) => `assets/pieces/Chess_${code}45.svg`;

@Component({
  selector: 'app-root',
  imports: [NgxChessBoardModule, AgentPanelComponent],
  templateUrl: './app.component.html',
  styleUrl: './app.component.scss',
})
export class AppComponent {
  @ViewChild('board') private board!: NgxChessBoardComponent;

  private readonly agent = inject(AgentService);
  /** chess.js fait foi pour la FEN : la bibliothèque d'affichage ne gère que le plateau. */
  private readonly game = new Chess();
  private readonly requests = new Subject<AnalyzeRequest>();
  private replaying = false;

  readonly demoLines = DEMO_LINES;
  readonly fen = signal(this.game.fen());
  readonly moveList = signal<string[]>([]);
  readonly loading = signal(false);
  readonly error = signal<string | null>(null);
  readonly analysis = signal<Analysis | null>(null);
  readonly boardSize = signal(boardSize());

  readonly icons: PieceIconInput = {
    whiteKingUrl: icon('klt'),
    whiteQueenUrl: icon('qlt'),
    whiteRookUrl: icon('rlt'),
    whiteBishopUrl: icon('blt'),
    whiteKnightUrl: icon('nlt'),
    whitePawnUrl: icon('plt'),
    blackKingUrl: icon('kdt'),
    blackQueenUrl: icon('qdt'),
    blackRookUrl: icon('rdt'),
    blackBishopUrl: icon('bdt'),
    blackKnightUrl: icon('ndt'),
    blackPawnUrl: icon('pdt'),
  };

  constructor() {
    // debounceTime évite un appel par coup quand on joue vite ; switchMap annule l'appel précédent.
    this.requests
      .pipe(
        tap(() => {
          this.loading.set(true);
          this.error.set(null);
        }),
        debounceTime(MOVE_DEBOUNCE_MS),
        switchMap((request) =>
          request.moves.length === 0
            ? of({ analysis: null, error: null })
            : this.agent.analyze(request).pipe(
                map((analysis) => ({ analysis, error: null })),
                catchError((error: Error) => of({ analysis: null, error: error.message })),
              ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe(({ analysis, error }) => {
        this.loading.set(false);
        this.analysis.set(analysis);
        this.error.set(error);
      });
  }

  @HostListener('window:resize')
  onResize(): void {
    this.boardSize.set(boardSize());
  }

  /** Appelé par l'échiquier après chaque coup, joué à la souris ou par le code. */
  onBoardMove(): void {
    if (!this.replaying) this.synchronize();
  }

  play(uci: string): void {
    this.board.move(toBoardMove(uci));
  }

  playLine(moves: string[]): void {
    this.replaying = true;
    this.board.reset();
    moves.forEach((uci) => this.board.move(toBoardMove(uci)));
    this.replaying = false;
    this.synchronize();
  }

  undo(): void {
    this.board.undo();
    this.synchronize();
  }

  flip(): void {
    this.board.reverse();
  }

  ask(question = ''): void {
    this.requests.next({ fen: this.game.fen(), moves: this.playedMoves(), question });
  }

  private synchronize(): void {
    this.game.reset();
    for (const { move } of this.board.getMoveHistory()) this.game.move(fromBoardMove(move));
    this.fen.set(this.game.fen());
    this.moveList.set(numberMoves(this.game.history()));
    this.ask();
  }

  private playedMoves(): string[] {
    return this.game.history({ verbose: true }).map((move) => move.lan);
  }
}

function boardSize(): number {
  const { innerWidth: width, innerHeight: height } = window;
  const available = width < 960 ? width - 32 : Math.min(width * 0.45, height - 250);
  return Math.round(Math.max(280, Math.min(560, available)) / 8) * 8;
}

/** Notre UCI « e7e8q » vers le format de ngx-chess-board, qui code la promotion par un chiffre. */
export function toBoardMove(uci: string): string {
  return uci.slice(0, 4) + (uci[4] ? 'qrbn'.indexOf(uci[4]) + 1 : '');
}

export function fromBoardMove(move: string) {
  const digit = Number(move.slice(4));
  return {
    from: move.slice(0, 2),
    to: move.slice(2, 4),
    promotion: digit ? 'qrbn'[digit - 1] : 'q',
  };
}

/** ['e4', 'e5', 'Nf3'] -> ['1. e4 e5', '2. Cf3'] */
export function numberMoves(history: string[]): string[] {
  const lines: string[] = [];
  for (let i = 0; i < history.length; i += 2) {
    lines.push(`${i / 2 + 1}. ${history.slice(i, i + 2).map(frenchSan).join(' ')}`);
  }
  return lines;
}
