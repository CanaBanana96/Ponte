import React, { useEffect, useMemo, useRef, useState } from "react";
import { useData } from "../lib/api.js";
import { ErrorNote, Loading, Seg } from "./Bits.jsx";
import Icon from "./Icon.jsx";

const KIND = { voice: "Reviews", policy: "Policy", hybrid: "Reviews and policy" };
const ORDER = { easy: 0, medium: 1, hard: 2 };

/* The 60 test questions, written and frozen before any tuning. Out of the main story: opened from a quiet link.
   Picking one closes the list and asks it on the voice chapter, exactly as it was tested. */
export default function QuestionsModal({ open, onClose, onPick }) {
  const { data, error, reload } = useData("/api/questions");
  const [kind, setKind] = useState("all");
  const box = useRef(null);
  const list = useMemo(() => {
    const rag = data?.rag || [];
    const chosen = kind === "all" ? rag : rag.filter((q) => q.type === kind);
    return [...chosen].sort((a, b) => a.star - b.star || ORDER[a.difficulty] - ORDER[b.difficulty]);
  }, [data, kind]);

  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => {
      if (e.key === "Escape") onClose();
      e.stopPropagation();
    };
    window.addEventListener("keydown", onKey, true);
    box.current?.focus();
    return () => window.removeEventListener("keydown", onKey, true);
  }, [open, onClose]);

  if (!open) return null;
  return (
    <div className="modal-back" onClick={onClose}>
      <div className="modal" role="dialog" aria-modal="true" aria-labelledby="qm-title" tabIndex={-1} ref={box} onClick={(e) => e.stopPropagation()}>
        <header className="modal-head">
          <div>
            <p className="ch-label">The test set</p>
            <h2 id="qm-title" className="modal-title">The {data?.rag?.length || 60} test questions</h2>
            <p className="muted small">Written with their answer keys and frozen before any tuning. Pick one to ask it in the Voice section.</p>
          </div>
          <button type="button" className="iconbtn" onClick={onClose} aria-label="Close the list">
            ×
          </button>
        </header>
        <Seg
          label="Kind of question"
          value={kind}
          onChange={setKind}
          options={[{ value: "all", label: "All" }, { value: "voice", label: "Reviews" }, { value: "policy", label: "Policy" }, { value: "hybrid", label: "Both" }]}
        />
        {error && <ErrorNote error={error} onRetry={reload} />}
        {!data && !error && <Loading lines={4} label="Loading the questions" />}
        <ol className="qm-list">
          {list.map((q) => (
            <li key={q.id}>
              <button type="button" className="qm-item" onClick={() => onPick(q.question)}>
                <span className="qm-meta">
                  {q.star}★ · {KIND[q.type] || q.type} · {q.difficulty}
                </span>
                <span className="qm-text">{q.question}</span>
                <Icon name="arrow" size={16} />
              </button>
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}
