// Turns the events of WS /ws/talk into what the page shows. Several spoken questions
// can be open at once, so each event is matched to its turn by number.

import { applyToTurn, fail, isOpen, type Link, newTurn, type Turn } from "./chat.ts";

export type VoiceEvent =
  | { type: "ready" | "idle" }
  | { type: "speech_start" | "speech_end" | "no_speech"; turn: number }
  | { type: "transcript"; turn: number; text: string }
  | { type: "sources"; turn: number; links: Link[] }
  | { type: "topics"; turn: number; topics: string[] }
  | { type: "token"; turn: number; text: string }
  | { type: "audio"; turn: number; sample_rate: number; pcm: string }
  | { type: "done"; turn: number }
  | { type: "error"; detail: string };

export function applyVoiceEvent(turns: Turn[], session: number, event: VoiceEvent): Turn[] {
  if (event.type !== "transcript" && event.type !== "sources" && event.type !== "topics" && event.type !== "token" && event.type !== "done") {
    return turns;
  }
  const voiceId = `${session}:${event.turn}`;
  const index = turns.findIndex((t) => t.voiceId === voiceId);
  if (event.type === "transcript") {
    const turn = { ...newTurn(event.text), voiceId };
    // A repeated number means a question split by a pause was rejoined: start it over.
    return index < 0 ? [...turns, turn] : turns.map((t, i) => (i === index ? turn : t));
  }
  if (index < 0) return turns;
  return turns.map((t, i) => (i === index ? applyToTurn(t, event) : t));
}

/** The voice connection ended: close this session's unanswered questions. */
export function failVoiceTurns(turns: Turn[], session: number): Turn[] {
  const mine = (t: Turn) => isOpen(t) && t.voiceId?.startsWith(`${session}:`);
  return turns.some(mine) ? turns.map((t) => (mine(t) ? fail(t) : t)) : turns;
}
