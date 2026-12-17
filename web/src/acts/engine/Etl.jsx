import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { streamSSE, useData } from "../../lib/api.js";
import { Card, Empty, ErrorNote, Loading } from "../../components/Bits.jsx";
import Inspector, { CodePart, Flow, InspectLayout, Part, Plain, Record, Rules, Steps, Text } from "../../components/Inspector.jsx";
import { withTerms } from "../../components/Term.jsx";
import { fmtInt } from "../../lib/format.js";
import { DQ_RULES, ENTITY, ENTITY_ORDER, ETL_FILES, RULE_BY_ID, checkLabel, checkValue, shortMark } from "./etlFacts.js";

const when = (iso) => {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? String(iso) : d.toLocaleString("en-US", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", second: "2-digit" });
};
const seconds = (a, b) => {
  const s = (new Date(b) - new Date(a)) / 1000;
  return Number.isFinite(s) ? `${s.toFixed(1)} s` : "–";
};

const STAGES = [
  { key: "extract", label: "Extract", file: ETL_FILES.extract },
  { key: "transform", label: "Transform", file: ETL_FILES.transform },
  { key: "validate", label: "Validate", file: ETL_FILES.validate },
  { key: "quarantine", label: "Quarantine", file: ETL_FILES.load },
  { key: "load", label: "Load", file: ETL_FILES.load },
  { key: "reconcile", label: "Reconcile", file: ETL_FILES.run },
];

const cap = (text) => text.charAt(0).toUpperCase() + text.slice(1);
const sum = (rows, key) => rows.reduce((total, row) => total + (Number(row[key]) || 0), 0);

/* Read the ETL's own log lines to know which stage it has reached. Pure, so it cannot drift from the log. */
export function liveProgress(lines) {
  const p = { started: false, runId: null, entity: null, entities: 0, extracted: 0, duplicates: 0, quarantined: 0, inserted: 0, updated: 0, warnings: 0, warehouse: false, checks: 0, failedChecks: 0, finished: false, failed: false };
  for (const line of lines) {
    let m;
    if ((m = /ETL run (\d+) started/.exec(line))) {
      p.started = true;
      p.runId = Number(m[1]);
    } else if ((m = /(\w+)\s+extracted=(\d+) duplicates=(\d+) quarantined=(\d+) inserted=(\d+) updated=(\d+) warnings=(\d+)/.exec(line))) {
      p.entity = m[1];
      p.entities += 1;
      p.extracted += Number(m[2]);
      p.duplicates += Number(m[3]);
      p.quarantined += Number(m[4]);
      p.inserted += Number(m[5]);
      p.updated += Number(m[6]);
      p.warnings += Number(m[7]);
    } else if (/warehouse rows written/.test(line)) p.warehouse = true;
    else if ((m = /reconcile .*\b(OK|MISMATCH)\s*$/.exec(line))) {
      p.checks += 1;
      if (m[1] === "MISMATCH") p.failedChecks += 1;
    } else if (/ETL run \d+ finished/.test(line)) p.finished = true;
    else if (/failed and was rolled back|Traceback|\bERROR\b/.test(line)) p.failed = true;
  }
  return p;
}

/* What each stage box shows: a number, a caption, and its lamp. */
function stageTiles({ counts, recon, run, live }) {
  if (live) {
    const p = live;
    const before = p.started && !p.warehouse && !p.failed;
    const work = (n) => (p.finished || p.warehouse ? "ok" : before ? "active" : n ? "ok" : "idle");
    return {
      extract: { value: fmtInt(p.extracted), caption: p.entity && !p.warehouse ? `reading ${p.entity}` : "rows read", status: work(p.entities) },
      transform: { value: fmtInt(p.extracted), caption: "rows cleaned", status: p.entities ? work(p.entities) : "idle" },
      validate: { value: "8 rules", caption: `${fmtInt(p.quarantined)} rows failed`, status: p.entities ? work(p.entities) : "idle" },
      quarantine: { value: fmtInt(p.quarantined), caption: "rows set aside", status: p.quarantined ? "fail" : p.warehouse || p.finished ? "ok" : "idle" },
      load: { value: fmtInt(p.inserted + p.updated), caption: `${fmtInt(p.inserted)} new · ${fmtInt(p.updated)} updated`, status: p.warehouse || p.finished ? "ok" : p.entities ? "active" : "idle" },
      reconcile: { value: `${p.checks - p.failedChecks} / 17`, caption: p.failedChecks ? "a check failed: rolled back" : "checks OK", status: p.failed || p.failedChecks ? "fail" : p.finished ? "ok" : p.warehouse ? "active" : "idle" },
    };
  }
  const extracted = sum(counts, "extracted"), quarantined = sum(counts, "quarantined");
  const inserted = sum(counts, "inserted"), updated = sum(counts, "updated");
  const changed = counts.filter((c) => c.extracted).length;
  const passed = recon.filter((r) => r.passed).length;
  const failedRun = run && run.status !== "success";
  const done = run ? "ok" : "idle";
  return {
    extract: { value: fmtInt(extracted), caption: extracted ? `rows read · ${changed} ${changed === 1 ? "entity" : "entities"} changed` : "rows changed since last run", status: done },
    transform: { value: fmtInt(extracted), caption: "rows cleaned", status: done },
    validate: { value: "8 rules", caption: `${fmtInt(quarantined)} rows failed`, status: done },
    quarantine: { value: fmtInt(quarantined), caption: "rows set aside", status: quarantined ? "fail" : done },
    load: { value: fmtInt(inserted + updated), caption: `${fmtInt(inserted)} new · ${fmtInt(updated)} updated`, status: failedRun ? "fail" : done },
    reconcile: { value: recon.length ? `${passed} / ${recon.length}` : "–", caption: recon.length && passed === recon.length ? "checks OK" : failedRun ? "run rolled back" : "checks", status: failedRun || passed < recon.length ? "fail" : done },
  };
}

function EntityTable({ rows, columns }) {
  if (!rows.length) return <p className="muted small">No entity had changed rows in this run.</p>;
  return (
    <table className="datatable compact">
      <thead>
        <tr>
          <th>Entity</th>
          {columns.map((c) => (
            <th key={c.key} className="num">
              {c.label}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.entity}>
            <td>{row.entity}</td>
            {columns.map((c) => (
              <td key={c.key} className={`num ${c.bad && row[c.key] ? "bad" : ""}`}>
                {fmtInt(row[c.key])}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/* The field a quarantine reason talks about, e.g. "csat_score is not a whole number…" → csat_score. */
const fieldOf = (reason) => (/^(\w+) /.exec(reason || "") || [])[1];

function QuarantineRows({ rows, showRun }) {
  return (
    <ul className="qrows">
      {rows.map((q, i) => (
        <li key={`${q.run_id}-${q.source_key}-${q.rule_id}-${i}`}>
          <details open={i === 0 && !!q.payload}>
            <summary>
              <span className="rule-id bad">{q.rule_id}</span>
              <span className="qrow-key">{q.source_key}</span>
              <span className="qrow-reason">{q.reason}</span>
              {showRun && <span className="muted small">run {q.run_id}</span>}
            </summary>
            {q.payload ? <Record record={q.payload} highlight={[fieldOf(q.reason)]} /> : <p className="muted small">{q.entity} · {RULE_BY_ID[q.rule_id]?.name}</p>}
          </details>
        </li>
      ))}
    </ul>
  );
}

function StageInspector({ stage, runId, run, counts, recon, quarantine, marks, recent, onClose }) {
  const s = STAGES.find((x) => x.key === stage);
  if (!s) return <Inspector open={false} onClose={onClose} hint="Click a stage of the pipeline to see what it does and what it did in this run." />;
  const active = counts.filter((c) => c.extracted || c.quarantined || c.inserted || c.updated || c.duplicates);
  const extracted = sum(counts, "extracted"), quarantined = sum(counts, "quarantined"), duplicates = sum(counts, "duplicates");
  const inserted = sum(counts, "inserted"), updated = sum(counts, "updated"), warnings = sum(counts, "warnings");
  const accepted = sum(counts, "accepted");
  const passed = recon.filter((r) => r.passed).length;
  const byRule = {};
  for (const q of quarantine) byRule[q.rule_id] = (byRule[q.rule_id] || 0) + 1;
  const eyebrow = `Stage ${STAGES.indexOf(s) + 1} of 6 · run ${runId ?? "–"}`;
  let body;
  if (stage === "extract")
    body = (
      <>
        <Plain>The pipeline first collects what is new. It reads the shop's databases and files, but only the rows that changed since the last successful run, so each run handles a small batch instead of copying everything again.</Plain>
        <Part label="In and out">
          <Flow items={[{ label: "Sources watched", value: "8 MySQL tables · 1 MongoDB collection · 3 CSV files" }, { label: `Rows read in run ${runId}`, value: fmtInt(extracted) }, { label: "Entities with changes", value: `${active.filter((c) => c.extracted).length} of ${ENTITY_ORDER.length}` }]} />
          {extracted === 0 && <p className="muted small">Nothing had changed since the run before, so nothing was read.</p>}
        </Part>
        <Part label="What happens, step by step">
          <Steps items={["Look up where the last run stopped for each source (its watermark).", "MySQL and MongoDB: read only rows changed after that point (record_updated_at).", "CSV files: fingerprint the file (SHA-256) and skip it if nothing changed.", "Save the newest change time as the next watermark, only if the whole run succeeds."]} />
        </Part>
        <Part label="Where each source is read from next · the watermarks">
          <table className="datatable compact">
            <thead>
              <tr>
                <th>Entity</th>
                <th>Read from</th>
                <th className="num">Run {runId}</th>
              </tr>
            </thead>
            <tbody>
              {ENTITY_ORDER.map((entity) => (
                <tr key={entity}>
                  <td>{entity}</td>
                  <td className="mono-cell">{shortMark(marks[entity])}</td>
                  <td className="num">{fmtInt(counts.find((c) => c.entity === entity)?.extracted ?? 0)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Part>
      </>
    );
  else if (stage === "transform")
    body = (
      <>
        <Plain>Tidies every row into one common format: stray spaces removed, place names written one way, text turned into real dates and numbers. It does not decide whether a row is good; the next stage does.</Plain>
        <Part label="In and out">
          <Flow items={[{ label: "Rows in", value: fmtInt(extracted) }, { label: "Rows out", value: fmtInt(extracted) }]} />
        </Part>
        <Part label="What happens, step by step">
          <Steps items={["Trim stray spaces. A blank value is marked missing, so the checks can see it.", "Write places one way: city in lower case, state in capitals, ZIP padded to five digits.", "Turn CSV text into dates and numbers. What cannot be converted is marked missing.", "Add each product's English category name from the translation file."]} />
        </Part>
        <Part label="What is cleaned, table by table">
          <Rules items={ENTITY_ORDER.map((entity) => ({ id: entity, text: cap(ENTITY[entity].transform) }))} />
        </Part>
        <Part label="One example, before → after">
          <Record record={{ city: "“ São Paulo ” → “são paulo”", state: "“sp” → “SP”", zip_code_prefix: "“1310” → “01310”", csat_score: "“abc” → missing (then rejected by DQ04)" }} />
        </Part>
      </>
    );
  else if (stage === "validate")
    body = (
      <>
        <Plain>Eight quality rules decide whether a row can be trusted: is anything missing, is an amount negative, is a score between 1 and 5? A row that fails is taken out and kept in quarantine, with the reason.</Plain>
        <Part label="In and out">
          <Flow items={[{ label: "Rows checked", value: fmtInt(extracted) }, { label: "Duplicate keys dropped", value: fmtInt(duplicates) }, { label: "Rows that broke a rule", value: fmtInt(quarantined), tone: quarantined ? "bad" : "ok" }, { label: "Rows accepted", value: fmtInt(accepted), tone: "ok" }]} />
        </Part>
        <Part label={`The 8 rules · what they caught in run ${runId}`}>
          <Rules
            items={DQ_RULES.map((rule) => {
              const n = rule.id === "DQ02" ? duplicates : rule.id === "DQ08" ? warnings : byRule[rule.id] || 0;
              return { id: rule.id, text: <><b>{rule.name}.</b> {rule.text}</>, result: n ? `${fmtInt(n)} ${rule.id === "DQ02" ? "dropped" : rule.id === "DQ08" ? "warned" : "rejected"}` : "0", tone: n && rule.hard ? "bad" : n ? "warn" : "" };
            })}
          />
        </Part>
        <Part label="What happens, step by step">
          <Steps items={["Check parents before children, so an item can look for its order.", "Each rule picks out its bad rows and records the rule ID and the reason.", "Rows that pass go on to staging. A warning (DQ08) is counted, and the row is kept."]} />
        </Part>
      </>
    );
  else if (stage === "quarantine")
    body = (
      <>
        <Plain>Bad rows are not thrown away. Each one is kept in a separate table (quarantine) with the rule it broke and its original values, so a person can fix it at the source.</Plain>
        <Part label="In and out">
          <Flow items={[{ label: `Rows set aside in run ${runId}`, value: fmtInt(quarantined), tone: quarantined ? "bad" : "ok" }, { label: "Good rows that still loaded", value: fmtInt(inserted + updated), tone: "ok" }]} />
        </Part>
        {quarantine.length > 0 ? (
          <Part label="The rejected rows · click one for its original values">
            <QuarantineRows rows={quarantine} />
          </Part>
        ) : (
          <Part label={recent.length ? "Nothing rejected in this run · most recent rejected rows" : "Rejected rows"}>
            {recent.length ? <QuarantineRows rows={recent} showRun /> : <p className="muted small">Every row has passed the quality rules so far.</p>}
          </Part>
        )}
        <Part label="Rules and checks">
          <Rules items={[{ id: "Kept", text: "Quarantined rows still count: every source row must end up staged or quarantined (reconciliation)." }, { id: "Run", text: "One bad row never stops the run. The good rows still load." }]} />
        </Part>
      </>
    );
  else if (stage === "load")
    body = (
      <>
        <Plain>Saves the good rows into the warehouse the charts read. Everything is saved together or not at all, so a failed run never leaves the numbers half-updated.</Plain>
        <Part label="Where the rows go">
          <Text>First the staging tables in PostgreSQL, then the star schema: dimensions, then the 4 fact tables. One transaction covers it all.</Text>
        </Part>
        <Part label="In and out">
          <Flow items={[{ label: "Rows accepted", value: fmtInt(accepted) }, { label: "Inserted (new key)", value: fmtInt(inserted) }, { label: "Updated (key already there)", value: fmtInt(updated) }]} />
        </Part>
        <Part label="What happens, step by step">
          <Steps items={["Save into staging: insert new rows, update changed ones (upsert on the source key).", "Fill the warehouse from this run's staged rows: dimensions first, then facts.", "If every check passes: save the watermarks, refresh the daily summary view, commit.", "If anything fails: undo everything (rollback). Staging, warehouse and watermarks stay as they were."]} />
        </Part>
        <Part label={`What run ${runId} moved`}>
          <EntityTable rows={active} columns={[{ key: "extracted", label: "Read" }, { key: "quarantined", label: "Quar.", bad: true }, { key: "inserted", label: "New" }, { key: "updated", label: "Upd." }]} />
        </Part>
        <Part label="Rules and checks">
          <Rules items={[{ id: "Upsert", text: "Safe to repeat: the same input twice gives 0 inserted, 0 updated (idempotent)." }, { id: "Commit", text: "All or nothing: the run is saved whole or not at all.", result: run?.status === "success" ? "committed" : run ? "rolled back" : null, tone: run?.status === "success" ? "ok" : "bad" }]} />
        </Part>
      </>
    );
  else
    body = (
      <>
        <Plain>Before anything is saved, the run proves that nothing was lost or invented on the way (reconciliation). It counts the rows at every step and adds up the money to the cent; one mismatch cancels the run.</Plain>
        <Part label="In and out">
          <Flow items={[{ label: "Checks run", value: fmtInt(recon.length) }, { label: "Passed", value: `${passed} of ${recon.length}`, tone: passed === recon.length ? "ok" : "bad" }]} />
        </Part>
        <Part label={`All ${recon.length} checks · source = target`}>
          <ul className="recon">
            {recon.map((r) => (
              <li key={r.check_name} className={r.passed ? "ok" : "fail"}>
                <span className={`okchip ${r.passed ? "ok" : "fail"}`}>{r.passed ? "OK" : "Fail"}</span>
                <span className="recon-name">{checkLabel(r.check_name)}</span>
                <span className="recon-values">{checkValue(r, r.source_value)}{Number(r.source_value) === Number(r.target_value) ? "" : ` ≠ ${checkValue(r, r.target_value)}`}</span>
              </li>
            ))}
          </ul>
          {!recon.length && <p className="muted small">This run recorded no checks.</p>}
        </Part>
        <Part label="What happens, step by step">
          <Steps items={["Count every source again: 8 MySQL tables, the MongoDB reviews, 2 CSV files.", "Each source count must equal the rows staged, or staged plus quarantined.", "Each of the 4 fact tables must hold exactly its staged rows.", "Item prices and payments are added up in MySQL and in PostgreSQL, and must match to the cent."]} />
        </Part>
        <Part label="Rules and checks">
          <Rules items={[{ id: "Stop", text: "One mismatch raises an error: the run is undone (rollback) and marked failed." }]} />
        </Part>
      </>
    );
  return (
    <Inspector eyebrow={eyebrow} title={stage === "validate" ? "Validate · 8 quality rules" : stage === "load" ? "Load · upsert, all or nothing" : stage === "reconcile" ? `Reconcile · ${recon.length || 17} checks` : s.label} onClose={onClose}>
      {body}
      <CodePart files={stage === "reconcile" ? [`${ETL_FILES.run} (reconcile)`] : stage === "quarantine" ? [`${ETL_FILES.validate} (split_rejects)`, `${ETL_FILES.load} (save_quarantine)`, "etl.quarantine"] : [s.file, ETL_FILES.run]} />
    </Inspector>
  );
}

export default function Etl() {
  const { data, error, loading, reload } = useData("/api/etl");
  const [pickedRun, setPickedRun] = useState(null);
  const [stage, setStage] = useState("extract");
  const [lines, setLines] = useState([]);
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState(null);
  const [runError, setRunError] = useState(null);
  const [held, setHeld] = useState(null); /* the finished run's own numbers, shown until its stored record has loaded */
  const terminal = useRef(null);
  const latest = data?.runs?.[0]?.run_id ?? null;
  const runId = pickedRun ?? latest;
  const detail = useData(`/api/etl/runs/${runId ?? 0}`);
  const fresh = detail.data?.run?.[0]?.run_id === runId || (runId == null && detail.data);
  const counts = (fresh && detail.data?.counts) || [];
  const recon = (fresh && detail.data?.reconciliation) || [];
  const quarantine = (fresh && detail.data?.quarantine) || [];
  const run = (data?.runs || []).find((r) => r.run_id === runId) || (fresh && detail.data?.run?.[0]) || null;
  const marks = useMemo(() => Object.fromEntries((detail.data?.watermarks || []).map((w) => [w.entity, w.last_value])), [detail.data]);
  const loaded = fresh && detail.data?.run?.[0]?.run_id === held?.runId;
  const live = useMemo(() => (running ? liveProgress(lines) : held && !loaded && pickedRun == null ? held : null), [running, lines, held, loaded, pickedRun]);
  const tiles = stageTiles({ counts, recon, run, live });
  const close = useCallback(() => setStage(null), []);

  useEffect(() => {
    if (terminal.current) terminal.current.scrollTop = terminal.current.scrollHeight;
  }, [lines]);

  const start = async () => {
    setLines([]);
    setHeld(null);
    setResult(null);
    setRunError(null);
    setRunning(true);
    let finished = false;
    const seen = [];
    try {
      await streamSSE("/api/etl/run", {}, (event) => {
        if (typeof event.line === "string") {
          seen.push(event.line);
          setLines((all) => [...all, event.line]);
        }
        if (event.done) {
          finished = true;
          setResult(event.code);
        }
      });
      if (!finished) setRunError("The ETL stopped without reporting a result. Check that MySQL, MongoDB and PostgreSQL are running, then try again.");
    } catch (e) {
      setRunError(e.message);
    } finally {
      const end = liveProgress(seen);
      setHeld(end.finished ? end : null);
      setRunning(false);
      setPickedRun(null);
      setStage(end.failed || end.failedChecks ? "reconcile" : end.quarantined ? "quarantine" : "reconcile");
      reload();
    }
  };

  return (
    <div className="etl-page">
      <InspectLayout wide inspector={<StageInspector stage={stage} runId={runId} run={run} counts={counts} recon={recon} quarantine={quarantine} marks={marks} recent={data?.quarantine || []} onClose={close} />}>
        <Card className="etl-run" eyebrow={running ? `Pipeline · run ${live?.runId ?? "…"} in progress` : runId != null ? `Pipeline · run ${runId}${runId === latest ? " · latest" : ""}${run ? ` · ${when(run.started_at)}` : ""}` : "Pipeline"} title="Six stages, one transaction">
          <p className="tab-note">{withTerms("ETL copies new data out of the sources, cleans and checks it, and loads it into the warehouse. Each box is one stage; the count under it is from the run shown. Click a stage to see what it did.")}</p>
          {error && <ErrorNote error={error} onRetry={reload} />}
          {loading && !data && <Loading lines={2} label="Reading the ETL run log" />}
          <ol className={`stages ${running ? "running" : ""}`} aria-label="ETL stages">
            {STAGES.map((s, i) => {
              const tile = tiles[s.key];
              return (
                <li key={s.key}>
                  <button type="button" className={`stage-btn ${tile.status} ${stage === s.key ? "sel" : ""}`} aria-pressed={stage === s.key} onClick={() => setStage(s.key)} title={`${s.label}: ${tile.value} · ${tile.caption}`}>
                    <span className="stage-top">
                      <span className="lamp" aria-hidden="true" />
                      <span className="stage-name">{s.label}</span>
                    </span>
                    <span className="stage-value">{tile.value}</span>
                    <span className="stage-caption">{tile.caption}</span>
                    <span className="sr-only">stage {i + 1}: {tile.status}</span>
                  </button>
                </li>
              );
            })}
          </ol>
          <div className="etl-actions">
            <button type="button" className="btn primary large" onClick={start} disabled={running}>
              {running ? "Running…" : "Run ETL with dirty rows"}
            </button>
            <span className="muted">{withTerms("Adds 5 deliberately bad survey rows and 1 duplicate. Bad rows go to quarantine with the rule they broke; good rows load.")}</span>
          </div>
          <div className="terminal" ref={terminal} role="log" aria-label="ETL log">
            {lines.length === 0 && !running && <span className="terminal-idle">$ python run_etl.py --dirty-fixture</span>}
            {lines.map((line, i) => (
              <div key={i} className={/\b(ERROR|CRITICAL|Traceback|FAIL(ED)?|MISMATCH)\b/.test(line) ? "bad" : /quarantin/i.test(line) && !/quarantined=0\b/.test(line) ? "warn" : /\bOK$|finished/.test(line) ? "good" : ""}>
                {line || " "}
              </div>
            ))}
            {running && <div className="terminal-cursor">▍</div>}
            {result != null && <div className={result === 0 ? "good" : "bad"}>{result === 0 ? "— finished, exit code 0 —" : `— stopped with exit code ${result} —`}</div>}
          </div>
          {runError && <ErrorNote error={runError} />}
        </Card>
      </InspectLayout>

      <Card className="etl-runs" eyebrow="Last runs · click one to show it in the pipeline above">
        {data && !data.runs?.length && <Empty title="No ETL run recorded">Press “Run ETL with dirty rows” to make the first one.</Empty>}
        {data?.runs?.length > 0 && (
          <table className="datatable compact pickable">
            <thead>
              <tr>
                <th>Run</th>
                <th>Started</th>
                <th className="num">Took</th>
                <th>Status</th>
                <th>Result</th>
              </tr>
            </thead>
            <tbody>
              {data.runs.map((r) => (
                <tr
                  key={r.run_id}
                  className={r.run_id === runId ? "selected" : "pick"}
                  tabIndex={0}
                  aria-selected={r.run_id === runId}
                  onClick={() => setPickedRun(r.run_id)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      setPickedRun(r.run_id);
                    }
                  }}
                >
                  <td>{r.run_id}</td>
                  <td className="nowrap">{when(r.started_at)}</td>
                  <td className="num nowrap">{seconds(r.started_at, r.finished_at)}</td>
                  <td>
                    <span className={`okchip ${r.status === "success" ? "ok" : "fail"}`}>{r.status}</span>
                  </td>
                  <td className="mono-cell">{r.message}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  );
}
