"use client";

import { type FormEvent, useEffect, useRef, useState } from "react";

import { AUDIENCES, type AudienceId } from "../lib/audience.ts";
import { serverUrl } from "../lib/brain.ts";
import { applyEvent, failOpenTurn, isOpen, MAX_QUESTION_CHARS, newTurn, type ServerEvent, type Turn } from "../lib/chat.ts";
import { illustrationFor } from "../lib/illustrations.ts";
import { readEvents } from "../lib/sse.ts";
import { useVoice } from "../lib/useVoice.ts";
import { ClayIcon } from "./ClayIcon.tsx";

// "off" hides the Talk button, for a server without speech (the hosted one).
const VOICE_ON = process.env.NEXT_PUBLIC_VOICE !== "off";

export default function Home() {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  // The server's signed memory of the last few turns, sent back with each question.
  const memory = useRef<string | undefined>(undefined);
  const end = useRef<HTMLDivElement>(null);
  const [audience, setAudience] = useState<AudienceId>("visitor");
  const voice = useVoice(serverUrl("ws"), setTurns, audience);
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

  useEffect(() => {
    // Braces matter: newer browsers return a value here, which React would call as a cleanup.
    end.current?.scrollIntoView({ block: "end" });
  }, [turns]);

  // One request per question; the reply streams back as Server-Sent Events.
  async function ask(text: string) {
    const question = text.trim();
    if (!question || busy) return;
    setTurns((t) => [...t, newTurn(question)]);
    setDraft("");
    try {
      const response = await fetch(`${serverUrl("http")}/chat`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ question, audience, memory: memory.current }),
      });
      if (!response.ok || !response.body) {
        // A refusal (too many questions, another site) comes with a reason to show.
        const reason = await response.json().then((r) => (typeof r.detail === "string" ? r.detail : undefined), () => undefined);
        setTurns((t) => failOpenTurn(t, reason));
        return;
      }
      for await (const event of readEvents<ServerEvent>(response.body)) {
        if (event.type === "done" && event.memory) memory.current = event.memory;
        setTurns((t) => applyEvent(t, event));
      }
    } catch {
      // Network failure: handled below.
    }
    setTurns(failOpenTurn); // no change if the answer finished
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    ask(draft);
  }

  return (
    <main>
      <header>
        <div className="intro">
          <h1>Saijyothi Kilaparthi</h1>
          <p>You&apos;re chatting with my digital twin, an AI that answers from facts about me. It can make mistakes.</p>
          <p className="notice">Your questions (typed, or spoken and turned into text) may be processed by an outside AI service (Groq), so don&apos;t share anything private.</p>
        </div>
        <div className="hero">
          <ClayIcon name="laptop" size={56} />
          <ClayIcon name="cap" size={56} />
          <ClayIcon name="robot" size={56} />
          <ClayIcon name="rocket" size={56} />
        </div>
      </header>

      <section aria-live="polite" className="turns">
        {turns.length === 0 && (
          <div className="welcome">
            <ClayIcon name="robot" size={96} />
            <p>Hi there! Pick a question below, or ask me about my projects, skills, studies or goals.</p>
          </div>
        )}
        {turns.map((turn, i) => (
          <article key={i}>
            <p className="question">{turn.question}</p>
            <div className="answer-row">
              <ClayIcon name={illustrationFor(turn.status === "done" ? turn.topics : [])} size={44} />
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
          {VOICE_ON && (
            <button
              type="button"
              className={talking ? "mic on" : "mic"}
              onClick={talking ? voice.stop : voice.start}
              disabled={voice.state === "finishing" || (!talking && isOpen(turns.at(-1)))}
              aria-pressed={talking}
            >
              {!talking ? "Talk" : voice.state === "listening" && voice.hearing === "hearing" ? "Done" : "Stop"}
            </button>
          )}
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
