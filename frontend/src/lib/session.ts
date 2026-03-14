let counter = 0;

export function nextSessionId(): string {
  counter += 1;
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `demo-session-${crypto.randomUUID()}`;
  }
  return `demo-session-${Date.now()}-${counter}`;
}
