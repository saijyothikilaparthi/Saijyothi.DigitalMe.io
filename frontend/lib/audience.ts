// Who the visitor says they are. The server decides what each type changes.

export const AUDIENCES = [
  { id: "visitor", label: "Just curious", ask: ["What projects have you built?", "Where did you study?", "What do you love?"] },
  { id: "recruiter", label: "Recruiter", ask: ["Tell me about your work", "What role are you looking for?", "Why should we hire you?"] },
  { id: "client", label: "Client", ask: ["What have you built?", "Are you open to client work?", "How can I contact you?"] },
  { id: "developer", label: "Developer", ask: ["How does Digital Me work?", "How does AI Varta work?", "How did you start coding?"] },
] as const;

export type AudienceId = (typeof AUDIENCES)[number]["id"];
