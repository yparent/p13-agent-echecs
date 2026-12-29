/** Contrat de POST /api/v1/agent/analyze. */
export interface AnalyzeRequest {
  fen: string;
  moves: string[];
  question: string;
}

export interface Analysis {
  fen: string;
  question: string;
  opening: { eco: string; name: string; french_name: string } | null;
  in_theory: boolean;
  theory_source: 'lichess' | 'repertoire_local';
  theory_moves: TheoryMove[];
  reference_games: ReferenceGame[];
  evaluation: Evaluation | null;
  knowledge: Passage[];
  videos: Video[];
  video_search_url: string | null;
  answer: string;
  answer_source: 'llm' | 'template';
  warnings: string[];
}

export interface TheoryMove {
  san: string;
  uci: string;
  games: number | null;
  white_pct?: number;
  draw_pct?: number;
  black_pct?: number;
}

export interface ReferenceGame {
  white: string;
  black: string;
  year: number | null;
  url: string;
}

export interface Evaluation {
  centipawns: number | null;
  mate_in: number | null;
  best_move: string | null;
  best_move_uci: string | null;
  principal_variation: string;
  depth: number;
  game_over: string | null;
}

export interface Passage {
  text: string;
  opening: string;
  source: string;
  score: number;
}

export interface Video {
  video_id: string;
  title: string;
  channel: string;
  thumbnail: string;
  url: string;
  embed_url: string;
}
