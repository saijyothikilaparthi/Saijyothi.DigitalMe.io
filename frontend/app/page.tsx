"use client";

import { type FormEvent, useEffect, useRef, useState } from "react";

import { AUDIENCES, type AudienceId } from "../lib/audience.ts";
import { applyEvent, failOpenTurn, isOpen, MAX_QUESTION_CHARS, newTurn, type Turn } from "../lib/chat.ts";
import { useVoice } from "../lib/useVoice.ts";

const BRAIN_URL = process.env.NEXT_PUBLIC_BRAIN_URL ?? "ws://localhost:8000";

export default function Home() {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const socket = useRef<WebSocket | null>(null);
  const end = useRef<HTMLDivElement>(null);
  const [audience, setAudience] = useState<AudienceId>("visitor");
  const voice = useVoice(BRAIN_URL, setTurns, audience);
  // Suggestions stay after each answer; ones already asked are dropped.
  const asked = new Set(turns.map((t) => t.question.toLowerCase()));
  const suggestions = AUDIENCES.find((a) => a.id === audience)!.ask.filter((s) => !asked.has(s.toLowerCase()));
  const talking = voice.state !== "off";
  const busy = talking || isOpen(turns.at(-1));
  const voiceStatus = {
    off: voice.problem,
    starting: "Starting the microphone…",
    listening: voice.speaking
      ? "Speaking… (your mic is paused)"
      : {
          waiting: "Listening. Ask a question, then pause.",
          hearing: "Hearing you… press Done if I don't notice you've finished.",
          thinking: "Got it, thinking…",
        }[voice.hearing],
    finishing: "Finishing the answer…",
  }[voice.state];

  useEffect(() => () => socket.current?.close(), []);
  useEffect(() => {
    // Braces matter: newer browsers return a value here, which React would call as a cleanup.
    end.current?.scrollIntoView({ block: "end" });
  }, [turns]);

  // One socket for the visit: the server remembers recent turns per connection.
  function send(message: string) {
    const open = socket.current;
    if (open?.readyState === WebSocket.OPEN) {
      open.send(message);
      return;
    }
    const ws = new WebSocket(`${BRAIN_URL}/ws/chat`);
    socket.current = ws;
    ws.onopen = () => ws.send(message);
    ws.onmessage = (e) => setTurns((t) => applyEvent(t, JSON.parse(e.data)));
    ws.onclose = () => {
      // Ignore a socket that has already been replaced.
      if (socket.current === ws) setTurns(failOpenTurn);
    };
  }

  function ask(text: string) {
    const question = text.trim();
    if (!question || busy) return;
    setTurns((t) => [...t, newTurn(question)]);
    setDraft("");
    send(JSON.stringify({ question, audience }));
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    ask(draft);
  }

  return (
    <main>
      <header>
        <h1>Sai Jyothi Kilaparthi</h1>
        <p>You&apos;re chatting with my digital twin, an AI that answers from facts about me. It can make mistakes.</p>
        <p className="notice">Your questions (typed, or spoken and turned into text) may be processed by an outside AI service (Groq), so don&apos;t share anything private.</p>
      </header>

      <section aria-live="polite" className="turns">
        {turns.map((turn, i) => (
          <article key={i}>
            <p className="question">{turn.question}</p>
            <div className={`answer ${turn.status}`}>
              <p>{turn.answer || (turn.status === "waiting" ? "Thinking…" : "")}</p>
              {turn.topics.length > 0 && turn.status === "done" && (
                <p className="topics">Answered from: {turn.topics.join(" · ")}</p>
              )}
              {/* Links, like topics, only for answers that used facts. */}
              {turn.links.length > 0 && turn.topics.length > 0 && turn.status === "done" && (
                <ul>
                  {turn.links.map((link) => (
                    <li key={link.url}>
                      <a href={link.url} target="_blank" rel="noreferrer">
                        {link.label}
                      </a>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </article>
        ))}
        <div ref={end} className="end" />
      </section>

      <footer>
        <div className="audience" role="group" aria-label="Who are you?">
          <span>I&apos;m here as:</span>
          {AUDIENCES.map((a) => (
            <button key={a.id} type="button" aria-pressed={a.id === audience} disabled={talking} onClick={() => setAudience(a.id)}>
              {a.label}
            </button>
          ))}
        </div>
        {suggestions.length > 0 && !talking && (
          <div className="suggestions">
            {suggestions.map((s) => (
              <button key={s} type="button" disabled={busy} onClick={() => ask(s)}>
                {s}
              </button>
            ))}
          </div>
        )}
        <p className="voice-status" role="status">
          {voiceStatus}
          {talking && voice.problem && ` ${voice.problem}`}
        </p>
        <form onSubmit={submit}>
          <button
            type="button"
            className={talking ? "mic on" : "mic"}
            onClick={talking ? voice.stop : voice.start}
            disabled={voice.state === "finishing" || (!talking && isOpen(turns.at(-1)))}
            aria-pressed={talking}
          >
            {!talking ? "Talk" : voice.state === "listening" && voice.hearing === "hearing" ? "Done" : "Stop"}
          </button>
          <input
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            maxLength={MAX_QUESTION_CHARS}
            placeholder="Ask me about my work"
            aria-label="Your question"
          />
          <button type="submit" disabled={busy || !draft.trim()}>
            Ask
          </button>
        </form>
      </footer>
    </main>
  );
}
