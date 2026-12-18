import { useEffect, useState } from "react";
import { api, post } from "../services/api";

const providers = [
  ["openai-codex", "OpenAI Codex", "Device sign-in"],
  ["openai-api", "OpenAI API", "API key"],
  ["anthropic", "Claude", "Anthropic API key"],
] as const;
type Provider = (typeof providers)[number][0];
type Accounts = Record<Provider, boolean>;

export function ProviderAccounts() {
  const [accounts, setAccounts] = useState<Accounts | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  async function refresh() {
    setBusy(true);
    setError("");
    try {
      setAccounts(await api<Accounts>("/accounts"));
      setMessage("");
    } catch (e) {
      setAccounts(null);
      setError(e instanceof Error ? e.message : "Could not check accounts.");
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => { void refresh(); }, []);

  async function open(provider: Provider) {
    if (!accounts) return;
    const remove = accounts[provider];
    setBusy(true);
    setMessage("");
    setError("");
    try {
      await post("/accounts", { provider, action: remove ? "remove" : "connect" });
      setMessage(remove
        ? "Type REMOVE in Kitty to forget the local credential, then refresh accounts."
        : provider === "openai-codex"
          ? "Follow the OpenAI device sign-in instructions in Kitty, then refresh accounts."
          : "Paste your key into the masked prompt in Kitty, then refresh accounts.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not open account setup.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="panel provider-accounts">
      <div className="panel-title"><h2>Provider accounts</h2><span>SETUP ONLY</span></div>
      <p>Ollama still answers every chat locally. These accounts have no access to your conversations or memories.</p>
      {accounts && providers.map(([id, name, method]) => (
        <div className="provider-row" key={id}>
          <div>
            <strong>{name}</strong>
            <small>{method} · {accounts[id] ? "Saved locally" : "Not set up"}</small>
          </div>
          <button disabled={busy} onClick={() => void open(id)}
            aria-label={accounts[id] ? "Remove " + name : "Connect " + name}>
            {accounts[id] ? "Remove" : id === "openai-codex" ? "Sign in" : "Add key"}
          </button>
        </div>
      ))}
      {accounts && <p className="muted">Enter keys only in Kitty on this PC. Jarvis saves them locally without checking whether they work.</p>}
      {message && <p role="status">{message}</p>}
      {error && <p role="alert" className="warning">{error}</p>}
      <button disabled={busy} onClick={() => void refresh()}>Refresh accounts</button>
    </section>
  );
}
