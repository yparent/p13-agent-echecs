import { Evaluation } from './models';

const PIECES: Record<string, string> = { N: 'C', B: 'F', R: 'T', Q: 'D', K: 'R' };

/** Notation française : Nf3 devient Cf3. */
export function frenchSan(san: string): string {
  return san.replace(/[NBRQK]/g, (piece) => PIECES[piece]);
}

/** Évaluation courte, du point de vue des blancs : +0.4, -1.2, Mat en 3. */
export function formatEvaluation(evaluation: Evaluation): string {
  if (evaluation.game_over) return evaluation.game_over;
  if (evaluation.mate_in !== null) return `Mat en ${Math.abs(evaluation.mate_in)}`;
  const pawns = (evaluation.centipawns ?? 0) / 100;
  return `${pawns > 0 ? '+' : ''}${pawns.toFixed(1)}`;
}

/** Part de la jauge donnée aux blancs, de 3 à 97 %. */
export function whiteShare(evaluation: Evaluation): number {
  if (evaluation.mate_in !== null) return evaluation.mate_in > 0 ? 97 : 3;
  const pawns = (evaluation.centipawns ?? 0) / 100;
  return Math.min(97, Math.max(3, 100 / (1 + Math.exp(-0.4 * pawns))));
}
