export type CodexUsage = {
  checked: string;
  windows: { label: string; used: number; reset: string | null }[];
};

const account = "(?:(?:my|the) )?(?:weekly |session |current )?(?:openai )?codex";
const metric = "(?:usage|quota|(?:rate )?limits?|allowance)";
const usageQuestion = new RegExp(
    "^(?:(?:whats|what is|what are|show|check|tell|give|how much is)(?: me)? )?"
    + account + " (?:current |weekly |session )?" + metric + "(?: left| remaining| today| right now)?$"
    + "|^how much " + account + "(?: " + metric + ")? (?:have i used|do i have left|is left|remains)$"
    + "|^when (?:does|do) " + account + "(?: " + metric + ")? reset$"
);

export function asksForUsage(text: string) {
  const command = text.toLowerCase().replace(/[’']/g, "").replace(/[,?!.]/g, "").trim()
    .replace(/^(?:hey )?jarvis\s+/, "").replace(/^(?:can|could|would) you /, "")
    .replace(/^please /, "").replace(/ please$/, "").replace(/\s+/g, " ");
  if (command === "/usage") return true;
  return usageQuestion.test(command);
}

export function usageSummary(data: CodexUsage, timezone: string) {
  const date = new Intl.DateTimeFormat("en-US", {
    timeZone: timezone, month: "short", day: "numeric", hour: "numeric", minute: "2-digit",
  });
  return "Codex · " + timezone + "\n\n" + data.windows.map(w =>
    w.label + " — " + w.used + "% used, " + Number((100 - w.used).toFixed(2)) + "% left."
    + (w.reset ? " Resets " + date.format(new Date(w.reset)) + "." : "")
  ).join("\n\n");
}
