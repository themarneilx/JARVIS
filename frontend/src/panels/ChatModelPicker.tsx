import { useEffect, useRef, useState } from "react";
import type { CloudBrain } from "../services/api";
import { ModelPanel } from "./ModelPanel";
import { ProviderAccounts } from "./ProviderAccounts";

export function ChatModelPicker({onPicker, cloud, localModel, disabled, switchBrain}: {
  cloud: CloudBrain | null;
  onPicker: (open: boolean) => void;
  localModel?: string;
  disabled: boolean;
  switchBrain: (next: CloudBrain | null) => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [mode, setMode] = useState<"Local" | "Cloud" | null>(null);
  const [applying, setApplying] = useState(false);
  const [error, setError] = useState("");
  const active = cloud ? "Cloud" : "Local";
  const name = cloud?.model ?? localModel ?? "Ollama";
  const open = mode !== null;
  useEffect(() => {
    if (open) {
      dialog.current?.showModal();
      onPicker(true);
      return () => onPicker(false);
    }
  }, [open, onPicker]);

  function select(next: CloudBrain | null) {
    dialog.current?.close();
    switchBrain(next);
  }

  return <>
    <button className="chat-channel" type="button" aria-haspopup="dialog"
      aria-label={`Choose model, ${active} · ${name}`} disabled={disabled}
      onClick={() => { setMode(active); setError(""); }}>
      <span className="status-dot" />
      <span>{active}</span>
      <b className="cloud-model" title={name}>{name}</b>
      <span aria-hidden="true">⌄</span>
    </button>
    <dialog className="brain-dialog" ref={dialog} aria-label="Choose model"
      onCancel={e => { if (applying) e.preventDefault(); }}
      onClose={() => setMode(null)}>
      <div className="brain-heading">
        <h2>Choose model</h2>
        <button aria-label="Close model picker" disabled={applying} onClick={() => dialog.current?.close()}>×</button>
      </div>
      <div className="brain-modes" role="group" aria-label="Model source">
        {(["Local", "Cloud"] as const).map(option =>
          <button key={option} disabled={applying} aria-pressed={mode === option}
            onClick={() => { setError(""); setMode(option); }}>{option}</button>)}
      </div>
      {mode === "Local" &&
        <ModelPanel changed={() => select(null)} cloudActive={!!cloud} busy={disabled}
          fail={setError} applying={setApplying} />}
      {mode === "Cloud" &&
        <ProviderAccounts cloud={cloud} switchBrain={select} disabled={disabled} compact />}
      {error && <p role="alert" className="warning">{error}</p>}
    </dialog>
  </>;
}
