// The microphone and speaker side of a spoken conversation over WS /ws/talk.

import { type Dispatch, type SetStateAction, useEffect, useRef, useState } from "react";

import { Chunker, CHUNK_SAMPLES, decodePcm } from "./audio.ts";
import type { Turn } from "./chat.ts";
import { applyVoiceEvent, failVoiceTurns, type VoiceEvent } from "./voice.ts";

export type VoiceState = "off" | "starting" | "listening" | "finishing";
// While listening: waiting for speech, hearing it, or working on a finished question.
export type Hearing = "waiting" | "hearing" | "thinking";

const ECHO_TAIL_S = 0.3; // keep the mic muted this long after the reply stops

type Session = {
  id: number;
  context: AudioContext;
  playUntil: number; // context time at which the queued reply audio ends
  stream?: MediaStream;
  socket?: WebSocket;
  node?: AudioWorkletNode;
  closed: boolean;
};

export function useVoice(url: string, setTurns: Dispatch<SetStateAction<Turn[]>>, audience: string) {
  const [state, setState] = useState<VoiceState>("off");
  const [speaking, setSpeaking] = useState(false);
  const [hearing, setHearing] = useState<Hearing>("waiting");
  const [problem, setProblem] = useState("");
  const current = useRef<Session | null>(null);
  const count = useRef(0);

  useEffect(() => () => end(current.current), []);

  function releaseMic(s: Session) {
    s.node?.disconnect();
    s.stream?.getTracks().forEach((track) => track.stop());
  }

  /** Close everything. Reply audio already queued is allowed to finish. */
  function end(s: Session | null, message = "") {
    if (!s || s.closed) return;
    s.closed = true;
    releaseMic(s);
    s.socket?.close();
    const left = Math.max(0, s.playUntil - s.context.currentTime);
    setTimeout(() => void s.context.close(), left * 1000 + 100);
    setTurns((t) => failVoiceTurns(t, s.id));
    if (current.current === s) {
      current.current = null;
      setState("off");
      setSpeaking(false);
      setProblem(message);
    }
  }

  function play(s: Session, pcm: string, rate: number) {
    const samples = decodePcm(pcm);
    if (!samples.length) return;
    const buffer = s.context.createBuffer(1, samples.length, rate);
    buffer.copyToChannel(samples, 0);
    const source = s.context.createBufferSource();
    source.buffer = buffer;
    source.connect(s.context.destination);
    const at = Math.max(s.playUntil, s.context.currentTime);
    source.start(at);
    s.playUntil = at + buffer.duration;
  }

  async function start() {
    if (current.current) return;
    setProblem("");
    setHearing("waiting");
    if (!navigator.mediaDevices?.getUserMedia) {
      setProblem("This browser only allows the microphone on localhost or a secure (https) page.");
      return;
    }
    setState("starting");
    // Created during the click, so the browser lets it play sound.
    const s: Session = { id: ++count.current, context: new AudioContext(), playUntil: 0, closed: false };
    current.current = s;
    try {
      s.stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
      if (s.closed) return releaseMic(s);
      await s.context.audioWorklet.addModule("/mic-worklet.js");
      await s.context.resume();
      if (s.closed) return releaseMic(s);
    } catch {
      end(s, "I couldn't use the microphone. Check that the browser is allowed to.");
      return;
    }

    const socket = new WebSocket(`${url}/ws/talk?audience=${encodeURIComponent(audience)}`);
    s.socket = socket;
    const chunker = new Chunker(s.context.sampleRate);
    let ready = false;
    let lastError = "";
    let muted = false;
    const node = new AudioWorkletNode(s.context, "mic");
    s.node = node;
    node.port.onmessage = (e: MessageEvent<Float32Array>) => {
      const nowMuted = s.context.currentTime < s.playUntil + ECHO_TAIL_S && s.playUntil > 0;
      if (nowMuted !== muted) setSpeaking((muted = nowMuted));
      for (const chunk of chunker.push(e.data)) {
        // Silence rather than nothing while the twin talks, so pauses are still timed.
        if (ready && socket.readyState === WebSocket.OPEN) {
          socket.send(muted ? new Int16Array(CHUNK_SAMPLES) : (chunk as Int16Array<ArrayBuffer>));
        }
      }
    };
    s.context.createMediaStreamSource(s.stream).connect(node);
    node.connect(s.context.destination); // it outputs nothing; this keeps it running

    socket.onmessage = (e) => {
      const event = JSON.parse(e.data) as VoiceEvent;
      if (event.type === "ready") {
        ready = true;
        setState("listening");
      } else if (event.type === "speech_start") setHearing("hearing");
      else if (event.type === "speech_end") setHearing("thinking");
      else if (event.type === "audio") play(s, event.pcm, event.sample_rate);
      else if (event.type === "idle") end(s);
      else if (event.type === "error") setProblem((lastError = event.detail));
      else {
        if (event.type === "done" || event.type === "no_speech") setHearing("waiting");
        setTurns((t) => applyVoiceEvent(t, s.id, event));
      }
    };
    // A refused connection and an unreachable server look the same to a browser.
    socket.onclose = () =>
      end(s, ready ? lastError || "The voice connection was lost." : "I couldn't connect for voice. Please try again in a minute.");
  }

  /** Stop listening; wait for answers still on their way. */
  function stop() {
    const s = current.current;
    if (!s) return;
    if (s.socket?.readyState !== WebSocket.OPEN) return end(s);
    releaseMic(s);
    setState("finishing");
    s.socket.send(JSON.stringify({ type: "stop" }));
  }

  return { state, speaking, hearing, problem, start, stop };
}
