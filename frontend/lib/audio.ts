// Audio conversions between the browser and WS /ws/talk.

export const SEND_RATE = 16_000; // the server expects 16 kHz mono 16-bit PCM
export const CHUNK_SAMPLES = SEND_RATE / 10; // sent in 100 ms pieces

/**
 * Turns microphone blocks at any sample rate into 16 kHz 100 ms chunks. Each output
 * sample is the average of the input samples it covers, which also damps the high
 * frequencies that would otherwise fold back into speech.
 */
export class Chunker {
  private readonly ratio: number;
  private input: number[] = [];
  private position = 0; // where the next output sample starts, in `input`
  private out = new Int16Array(CHUNK_SAMPLES);
  private filled = 0;

  constructor(inputRate: number) {
    this.ratio = inputRate / SEND_RATE;
  }

  push(block: Float32Array): Int16Array[] {
    for (const sample of block) this.input.push(sample);
    const chunks: Int16Array[] = [];
    while (this.position + this.ratio <= this.input.length) {
      const from = Math.floor(this.position);
      const to = Math.max(from + 1, Math.floor(this.position + this.ratio));
      let sum = 0;
      for (let i = from; i < to; i++) sum += this.input[i];
      this.out[this.filled++] = Math.round(Math.max(-1, Math.min(1, sum / (to - from))) * 32767);
      this.position += this.ratio;
      if (this.filled === CHUNK_SAMPLES) {
        chunks.push(this.out);
        this.out = new Int16Array(CHUNK_SAMPLES);
        this.filled = 0;
      }
    }
    const used = Math.floor(this.position);
    this.input.splice(0, used);
    this.position -= used;
    return chunks;
  }
}

/** Base64 16-bit little-endian PCM, as sent by the server, to samples in [-1, 1]. */
export function decodePcm(base64: string): Float32Array<ArrayBuffer> {
  const bytes = atob(base64);
  const samples = new Float32Array(bytes.length >> 1);
  for (let i = 0; i < samples.length; i++) {
    const value = bytes.charCodeAt(2 * i) | (bytes.charCodeAt(2 * i + 1) << 8);
    samples[i] = ((value << 16) >> 16) / 32768;
  }
  return samples;
}
