export function newCommandId(): string {
  const c = (typeof crypto !== "undefined" ? crypto : null) as Crypto | null;
  if (c && typeof c.randomUUID === "function") {
    return "ui-" + c.randomUUID();
  }
  return "ui-" + Date.now().toString(36) + "-" + Math.random().toString(36).slice(2);
}
