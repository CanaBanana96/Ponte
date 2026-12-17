import React from "react";

/* A request that was stopped: which gate stopped it, and why. */
export default function Refusal({ refused, question }) {
  if (!refused) return null;
  return (
    <div className="refusal" role="alert">
      <div className="refusal-gate" aria-hidden="true">
        <span />
        <span />
        <span />
      </div>
      <div>
        <p className="eyebrow">Refused at the gate · {refused.stage}</p>
        {question && <p className="refusal-q">“{question}”</p>}
        <p className="refusal-reason">{String(refused.reason || "").split("\n")[0]}</p>
        <p className="muted">Nothing was generated and no data was touched.</p>
      </div>
    </div>
  );
}
