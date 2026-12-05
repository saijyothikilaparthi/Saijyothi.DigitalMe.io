// Turns the events of WS /ws/chat into what the page shows.

export type Link = { label: string; url: string };

export type Turn = {
  question: string;
  answer: string;
  links: Link[];
  status: "waiting" | "answering" | "done" | "failed";
};

export type ServerEvent =
  | { type: "sources"; links: Link[] }
  | { type: "token"; text: string }
  | { type: "done" }
  | { type: "error"; detail: string };

export const MAX_QUESTION_CHARS = 500; // the server's limit

export const FAILED_REPLY = "Sorry, I couldn't answer that. Please try again.";

export function newTurn(question: string): Turn {
  return { question, answer: "", links: [], status: "waiting" };
}

export function isOpen(turn: Turn | undefined): boolean {
  return turn?.status === "waiting" || turn?.status === "answering";
}

/** Apply one server event to the question being answered (the last turn). */
export function applyEvent(turns: Turn[], event: ServerEvent): Turn[] {
  const last = turns.at(-1);
  if (!last || !isOpen(last)) return turns;
  let next: Turn;
  switch (event.type) {
    case "sources":
      // Only web links are made clickable.
      next = { ...last, links: event.links.filter((l) => /^https?:\/\//i.test(l.url)) };
      break;
    case "token":
      next = { ...last, answer: last.answer + event.text, status: "answering" };
      break;
    case "done":
      next = { ...last, status: "done" };
      break;
    case "error":
      next = fail(last);
      break;
    default:
      return turns;
  }
  return [...turns.slice(0, -1), next];
}

/** The connection dropped or the server refused: close the open question. */
export function failOpenTurn(turns: Turn[]): Turn[] {
  const last = turns.at(-1);
  return last && isOpen(last) ? [...turns.slice(0, -1), fail(last)] : turns;
}

function fail(turn: Turn): Turn {
  // Keep any text already received.
  return { ...turn, answer: turn.answer || FAILED_REPLY, status: "failed" };
}
