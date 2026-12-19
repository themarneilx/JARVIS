import { useEffect, useState } from "react";
import { api, post, type CloudBrain, type CloudProvider, type ProfileFile } from "../services/api";

const providers = [
  ["openai-codex", "OpenAI Codex", "Device sign-in"],
  ["openai-api", "OpenAI API", "API key"],
  ["anthropic", "Claude", "Anthropic API key"],
] as const;
type Provider = CloudProvider;
type Accounts = Record<Provider, boolean>;

type Preview = {review: string; content: Partial<Record<ProfileFile, string>>};

export function ProviderAccounts({cloud, switchBrain, disabled, compact = false}: {
  compact?: boolean;
  cloud: CloudBrain | null;
  switchBrain: (brain: CloudBrain | null) => void;
  disabled: boolean;
}) {
  const [provider, setProvider] = useState<Provider>(cloud?.provider ?? "openai-api");
  const [models, setModels] = useState<string[]>([]);
  const [model, setModel] = useState("");
  const [consent, setConsent] = useState(false);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [files, setFiles] = useState<ProfileFile[]>([]);
  function clearReview() {
    setPreview(null);
    setFiles([]);
    setConsent(false);
  }
  async function reviewProfile() {
    clearReview();
    setError("");
    setBusy(true);
    try {
      setPreview(await post<Preview>("/cloud/profile", {provider, model}));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Profile unavailable.");
    } finally {
      setBusy(false);
    }
  }
  function resetCatalog() {
    setModels([]);
    setModel("");
    clearReview();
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
      {!compact && <>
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
      </>}
      {compact && accounts && !Object.values(accounts).some(Boolean) &&
        <p>Connect OpenAI or Claude in Settings → Provider accounts first.</p>}
      {accounts && providers.some(([id]) => accounts[id]) && (
        <div className="cloud-picker">
          <div className="cloud-account-select">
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
          </div>
          {models.length > 0 && <>
            <label>Cloud model
              <select value={model} disabled={busy || disabled} onChange={e => {
                clearReview();
                setModel(e.target.value);
              }}>
                {models.map(id => <option key={id} value={id}>{id}</option>)}
              </select>
            </label>
            <p className="muted">A new chat clears your draft. Maps and saved-city weather use your internet settings. Recognized preference corrections go to local memory review. Desktop tools stay off.</p>
            <button disabled={busy || disabled} onClick={() => preview ? clearReview() : void reviewProfile()}>
              {preview ? "Clear profile selection" : "Review Hermes profile"}
            </button>
            {preview && <div className="profile-preview">
              <p>Preview before sharing. Selected files go to {provider === "anthropic" ? "Anthropic" : "OpenAI"} read-only on every turn. Check for private details.</p>
              {(Object.keys(preview.content) as ProfileFile[]).map(name => (
                <div key={name}>
                  <label className="check-label">
                    <input type="checkbox" aria-label={`Share ${name} read-only`} checked={files.includes(name)} onChange={e => {
                      setConsent(false);
                      setFiles(e.target.checked ? [...files, name] : files.filter(item => item !== name));
                    }}/>
                    <code>{name}</code>
                  </label>
                  <details><summary aria-label={`Preview ${name}`}>Preview</summary><pre tabIndex={0}>{preview.content[name]}</pre></details>
                </div>
              ))}
            </div>}
            <label className="check-label">
              <input type="checkbox" checked={consent} onChange={e => setConsent(e.target.checked)} />
              Send this new chat, voice transcripts (including hands-free messages){files.length ? " and " + files.join(", ") : ""} to {provider === "anthropic" ? "Anthropic" : "OpenAI"}. Charges may apply.
            </label>
            <button className="primary" disabled={disabled || busy || !consent || !model}
              onClick={() => switchBrain({provider, model, ...(preview && files.length ? {profile: {review: preview.review, files}} : {})})}>Start cloud chat</button>
          </>}
        </div>
      )}
      {message && <p role="status">{message}</p>}
      {error && <p role="alert" className="warning">{error}</p>}
      {!compact && <button disabled={busy} onClick={() => void refresh()}>Refresh accounts</button>}
      {busy && <p aria-live="polite">Loading…</p>}
      {accounts?.["openai-codex"] && <p className="muted">Type <code>/usage</code> in chat to check your Codex limits.</p>}
    </section>
  );
}
