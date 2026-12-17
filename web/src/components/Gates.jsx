import React from "react";
import { fmtMs } from "../lib/format.js";
import { gateStates } from "../lib/ask.js";
import { withTerms } from "./Term.jsx";

/* The pipeline as lamps. Each lights when its stage reports; the one that stops a request turns crimson.
   layout="row" is one line (wide cards); layout="grid" is a numbered 3 × 2 grid for a narrow card. */
export default function Gates({ state, steps, details = {}, wide = false, layout = "row" }) {
  const gates = gateStates(state, steps);
  const failed = gates.find((g) => g.status === "fail");
  const grid = layout === "grid";
  return (
    <div className={`gates ${wide ? "wide" : ""} ${grid ? "grid" : ""}`}>
      <ol className="gate-row">
        {gates.map((gate, i) => (
          <li key={gate.key} className={`gate ${gate.status}`}>
            <div className="gate-top">
              {grid && <span className="gate-n" aria-hidden="true">{i + 1}</span>}
              <span className="lamp" aria-hidden="true" />
              <span className="gate-label">{withTerms(gate.label)}</span>
              <span className="gate-ms">{gate.status === "active" ? (grid ? "working…" : "…") : gate.status === "fail" && grid ? "stopped" : fmtMs(gate.ms) || (grid ? (gate.status === "ok" ? "done" : "waiting") : "")}</span>
            </div>
            {wide && <div className="gate-detail">{gate.status === "ok" || gate.status === "fail" ? details[gate.key] : null}</div>}
            <span className="sr-only">
              step {i + 1}: {gate.status}
            </span>
          </li>
        ))}
      </ol>
      {failed && (
        <div className="gate-fail" role="alert">
          <b>Stopped at {failed.label.toLowerCase()}.</b> {String(failed.reason || "").split("\n")[0]}
        </div>
      )}
    </div>
  );
}
