import { expect, it } from "vitest";
import { asksForUsage, usageSummary } from "../src/services/usage";

it.each(["whats my codex usage?", "What's my Codex usage?", "/usage", "How much Codex do I have left?",
  "Hey Jarvis, check my Codex quota.", "When does my Codex limit reset?", "show me my Codex weekly usage"
])("recognizes %s", text => expect(asksForUsage(text)).toBe(true));

it.each(["show my CPU usage", "explain Codex usage", "What is Codex?", "How do I reduce my Codex usage?", "/usage reset",
  "show me my codex usage and post it online"])("leaves %s alone", text => expect(asksForUsage(text)).toBe(false));

it("shows reset times in Jarvis's timezone without inventing missing windows", () => {
  const output = usageSummary({checked: "2026-12-18T00:00:00Z", windows: [
    {label:"Weekly", used: 27.8, reset:"2026-12-19T18:00:00Z"}
  ]}, "Asia/Manila");
  expect(output).toContain("72.2% left");
  expect(output).toContain("Dec 20");
  expect(output).not.toContain("Session");
});
