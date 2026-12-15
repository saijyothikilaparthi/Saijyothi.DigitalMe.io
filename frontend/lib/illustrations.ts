// Which clay picture goes beside an answer, from the topics it was answered from.

export type Illustration = "laptop" | "cap" | "rocket" | "robot" | "bulb" | "mail" | "heart";

const BY_TOPIC: Record<string, Illustration> = {
  education: "cap",
  certifications: "cap",
  skills: "laptop",
  strengths: "laptop",
  languages: "laptop",
  work: "rocket",
  projects: "rocket",
  opulence: "rocket",
  "ai varta": "rocket",
  balaguruai: "rocket",
  "digital me": "robot",
  goals: "bulb",
  contact: "mail",
  about: "heart",
  interests: "heart",
  personality: "heart",
};

/** The first topic with a picture decides it; the twin's robot otherwise. */
export function illustrationFor(topics: string[]): Illustration {
  for (const topic of topics) {
    const found = BY_TOPIC[topic.trim().toLowerCase()];
    if (found) return found;
  }
  return "robot";
}
