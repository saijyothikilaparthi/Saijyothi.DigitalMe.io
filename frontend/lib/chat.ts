// Turns the events of POST /chat (streamed) into what the page shows.

export type Link = { label: string; url: string };

export type Turn = {
  question: string;
  answer: string;
  links: Link[];
  topics: string[]; // what the facts behind the answer were about ("AI Varta", "Skills")
  status: "waiting" | "answering" | "done" | "failed";
  voiceId?: string; // set for spoken questions: "<mic session>:<server turn number>"
};

export type ServerEvent =
  | { type: "sources"; links: Link[] }
  | { type: "topics"; topics: string[] }
  | { type: "token"; text: string }
  | { type: "done"; memory?: string }
  | { type: "error"; detail: string };

export const MAX_QUESTION_CHARS = 500; // the server's limit

export const FAILED_REPLY = "Sorry, I couldn't answer that. Please try again.";

export function newTurn(question: string): Turn {
  return { question, answer: "", links: [], topics: [], status: "waiting" };
}

export function isOpen(turn: Turn | undefined): boolean {
  return turn?.status === "waiting" || turn?.status === "answering";
}

/** Apply one server event to the question being answered (the last turn). */
export function applyEvent(turns: Turn[], event: ServerEvent): Turn[] {
  const last = turns.at(-1);
  if (!last || !isOpen(last) || last.voiceId) return turns;
  const next = applyToTurn(last, event);
  return next === last ? turns : [...turns.slice(0, -1), next];
}

/** One server event applied to the turn it belongs to. */
export function applyToTurn(turn: Turn, event: ServerEvent): Turn {
  switch (event.type) {
    case "sources":
      // Only web links are made clickable.
      return {
        ...turn,
        links: event.links.filter((l) => /^https?:\/\//i.test(l.url)),
      };
    case "topics":
      return { ...turn, topics: event.topics };
    case "token":
      return { ...turn, answer: turn.answer + event.text, status: "answering" };
    case "done":
      return { ...turn, status: "done" };
    case "error":
      return fail(turn);
    default:
      return turn;
  }
}

/** The connection dropped or the server refused (with its reason, if it gave one):
 * close the open question. */
export function failOpenTurn(turns: Turn[], reason?: string): Turn[] {
  const last = turns.at(-1);
  return last && isOpen(last) && !last.voiceId ? [...turns.slice(0, -1), fail(last, reason)] : turns;
}

export function fail(turn: Turn, reason = FAILED_REPLY): Turn {
  // Keep any text already received.
  return { ...turn, answer: turn.answer || reason, status: "failed" };
}
