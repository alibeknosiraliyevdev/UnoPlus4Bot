// The API's request and response bodies. See backend/app/schemas.

export type Color = "red" | "blue" | "green" | "yellow";
export const COLORS: readonly Color[] = ["red", "blue", "green", "yellow"];

export interface Card {
  id: number;
  value: string;
  color: Color | null;
}

export interface PublicUser {
  id: number;
  name: string;
  photo_url: string | null;
}

export interface Me extends PublicUser {
  username: string | null;
}

/** What the admin sees of a user. `name` has the last name too. */
export interface Person extends Me {
  telegram_id: number;
}

/** Pressed Start in the bot, only opened the Mini App, or not known. */
export type AudienceGroup = "started" | "only_app" | "others";

export interface People {
  counts: Record<AudienceGroup, number>;
  /** One page, the last to come first. */
  users: Person[];
}

/** How many people came and played, for the admin. Days are in Uzbek time. */
export interface Activity {
  /** Today first. */
  days: { day: string; active: number; new: number; games: number }[];
  /** Different people active on any of the days. */
  active: number;
  /** The first day on which active people were counted. */
  active_since: string | null;
  users: number;
}

export interface Room {
  id: string;
  mode: "private" | "group" | "quick";
  status: "open" | "playing" | "closed";
  owner_id: number;
  max_players: number;
  code: string;
  invitation_link: string;
  players: (PublicUser & { seat: number })[];
  active_game_id: string | null;
  /** Seconds until a quick game starts by itself. */
  starts_in: number | null;
  /** The newest ones written while waiting. A game has its own chat. */
  messages: Message[];
}

export interface GamePlayer extends PublicUser {
  card_count: number;
  /** Set once the player has no cards left. The others go on until one of them remains. */
  place: number | null;
}

export interface Message {
  id: number;
  user_id: number;
  name: string;
  text: string;
}

export interface Game {
  id: string;
  version: number;
  room_id: string;
  phase: "play" | "after_draw" | "choose_color" | "finished";
  players: GamePlayer[];
  hand: Card[];
  playable_card_ids: number[];
  top_card: Card;
  color: Color | null;
  draw_pile_count: number;
  current_player_id: number;
  direction: 1 | -1;
  decision: number;
  seconds_left: number | null;
  uno_pending_player_id: number | null;
  /** Cards from draw cards for the current player: play another one or draw them. */
  pending_draw: number;
  /** The latest UNO call, so that every player can hear it. */
  last_uno_call: UnoCall | null;
  /** Set while the others can vote to send away the current player, who has missed a turn. */
  removal_vote: RemovalVote | null;
  results: { user_id: number; name: string; placement: number; score: number }[] | null;
  /** The newest ones. A new message does not change `version`. */
  messages: Message[];
}

export interface RemovalVote {
  user_id: number;
  votes: number;
  /** More than half of the others at the table. */
  needed: number;
  voted: boolean;
}

export interface UnoCall {
  /** Grows with each change of the game; tells calls apart. */
  sequence: number;
  user_id: number;
}

export interface Statistics {
  games_played: number;
  wins: number;
  losses: number;
  win_rate: number;
  total_score: number;
}

export interface LeaderboardRow {
  place: number;
  user: PublicUser;
  statistics: Statistics;
}

export interface HistoryRow {
  game_id: string;
  finished_at: string;
  placement: number;
  score: number;
  player_count: number;
}
