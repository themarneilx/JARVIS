import { useEffect, useState } from "react";
import { api, post, type CloudBrain, type CloudProvider } from "../services/api";

const providers = [
  ["openai-codex", "OpenAI Codex", "Device sign-in"],
  ["openai-api", "OpenAI API", "API key"],
  ["anthropic", "Claude", "Anthropic API key"],
] as const;
type Provider = CloudProvider;
type Accounts = Record<Provider, boolean>;

export function ProviderAccounts({cloud, switchBrain, disabled}: {
  cloud: CloudBrain | null;
  switchBrain: (brain: CloudBrain | null) => void;
  disabled: boolean;
}) {
  const [provider, setProvider] = useState<Provider>(cloud?.provider ?? "openai-api");
  const [models, setModels] = useState<string[]>([]);
  const [model, setModel] = useState("");
  const [consent, setConsent] = useState(false);
  function resetCatalog() {
    setModels([]);
    setModel("");
    setConsent(false);
  }
  async function loadModels() {
    setBusy(true);
    setError("");
    setMessage("");
    resetCatalog();
    try {
      const result = await post<{models:string[]}>("/cloud/models", {provider});
      if (!result.models.length) throw new Error("This account returned no supported chat models.");
      setModels(result.models);
      const efficient = result.models.find(id => /mini|haiku/i.test(id));
      setModel(result.models.find(id => cloud?.model === id) ?? efficient ?? result.models[0]);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load models.");
    } finally {
      setBusy(false);
    }
  }
  const [accounts, setAccounts] = useState<Accounts | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  async function refresh() {
    setBusy(true);
    setError("");
    try {
      const saved = await api<Accounts>("/accounts");
      setAccounts(saved);
      resetCatalog();
      setProvider(current => saved[current] ? current : providers.find(([id]) => saved[id])?.[0] ?? current);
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
    resetCatalog();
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
      <div className="panel-title"><h2>Provider accounts</h2><span>{cloud ? "CLOUD ACTIVE" : "OPTIONAL"}</span></div>
      <p>Connect an account, then choose a model to start a separate cloud conversation through Hermes.</p>
      {accounts && providers.map(([id, name, method]) => (
        <div className="provider-row" key={id}>
          <div>
            <strong>{name}</strong>
            <small>{method} · {accounts[id] ? "Saved locally" : "Not set up"}</small>
          </div>
          <button disabled={busy || disabled || cloud?.provider === id} onClick={() => void open(id)}
            aria-label={accounts[id] ? "Remove " + name : "Connect " + name}>
            {accounts[id] ? "Remove" : id === "openai-codex" ? "Sign in" : "Add key"}
          </button>
        </div>
      ))}
      {accounts && <p className="muted">Enter keys only in Kitty on this PC. Jarvis saves them locally without checking whether they work.</p>}
      {accounts && providers.some(([id]) => accounts[id]) && (
        <div className="cloud-picker">
          <label>Cloud account
            <select value={provider} disabled={busy || disabled} onChange={e => {
              resetCatalog();
              setProvider(e.target.value as Provider);
              setError("");
            }}>
              {providers.filter(([id]) => accounts[id]).map(([id, name]) => <option value={id} key={id}>{name}</option>)}
            </select>
          </label>
          <button disabled={busy || disabled} onClick={() => void loadModels()}>Load models</button>
          {models.length > 0 && <>
            <label>Cloud model
              <select value={model} disabled={busy || disabled} onChange={e => {
                setConsent(false);
                setModel(e.target.value);
              }}>
                {models.map(id => <option key={id} value={id}>{id}</option>)}
              </select>
            </label>
            <p className="muted">Try mini or Haiku for everyday questions. Access, limits and pricing depend on your account. Desktop tools, web lookups and local memories stay off.</p>
            <label className="check-label">
              <input type="checkbox" checked={consent} onChange={e => setConsent(e.target.checked)} />
              Send this new chat and voice transcripts, including hands-free messages, to {provider === "anthropic" ? "Anthropic" : "OpenAI"}. Charges may apply.
            </label>
            <button className="primary" disabled={disabled || busy || !consent || !model}
              onClick={() => switchBrain({provider, model})}>Start cloud chat</button>
          </>}
        </div>
      )}
      {message && <p role="status">{message}</p>}
      {error && <p role="alert" className="warning">{error}</p>}
      <button disabled={busy} onClick={() => void refresh()}>Refresh accounts</button>
    </section>
  );
}
