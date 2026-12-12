import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

const active = status => ["running", "queued"].includes(status);
const date = value => new Date(value).toLocaleString(undefined, {dateStyle: "short", timeStyle: "short"});
const title = value => value.replaceAll("_", " ");
const route = () => new URLSearchParams(location.search).get("run") || "";
async function api(path, options) {
  const response = await fetch("/api/" + path, options);
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.detail || `Request failed (HTTP ${response.status}).`);
  }
  return response.json();
}

function Status({value}) {
  return <span className={"status " + value}><i />{title(value)}</span>;
}

function Intake({scenarios, onStart}) {
  const [selected, select] = useState("");
  const [incident, edit] = useState("");
  const [busy, submitting] = useState(false);
  const [error, fail] = useState("");
  const scenario = scenarios.find(s => s.id === selected) || scenarios[0];
  async function submit(event) {
    event.preventDefault();
    submitting(true); fail("");
    try {
      const body = {scenario_id: scenario.id};
      if (incident.trim()) body.incident = incident.trim();
      const run = await api("investigations", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
      onStart(run.id);
    } catch (e) { fail(e.message); submitting(false); }
  }
  return <>
    <header><p className="eyebrow">Investigation desk</p><h1>New investigation</h1>
      <p>Select an incident environment and review its diagnostic evidence.</p></header>
    <form onSubmit={submit} className="intake">
      <section className="panel"><div className="section-head"><h2>Incident environments</h2><span className="count">{scenarios.length}</span></div>
        <fieldset aria-label="Incident environments">{scenarios.map(s => <label className={"choice " + (scenario.id === s.id ? "chosen" : "")} key={s.id}>
          <input type="radio" name="scenario" checked={scenario.id === s.id} onChange={() => {select(s.id); edit("");}} />
          <span><strong>{s.title}</strong><small>{s.description}</small></span></label>)}</fieldset>
      </section>
      <section className="panel setup"><h2>Run setup</h2>
        {scenario && <><h3>Services in scope</h3><div className="tags">{scenario.services.map(s => <code key={s}>{s}</code>)}</div>
        <label htmlFor="incident"><h3>Incident description <small>Optional</small></h3></label>
        <textarea id="incident" rows="5" maxLength="2000" placeholder={scenario.description} value={incident} onChange={e => edit(e.target.value)}/>
        <small>Leave blank to use the selected incident.</small></>}
        {error && <p role="alert">{error}</p>}
        <button className="primary" disabled={!scenario || busy}>{busy ? "Starting…" : "Start investigation"} <span aria-hidden="true">→</span></button>
      </section>
    </form></>;
}

function Refs({ids, inspect}) {
  return <span className="refs">{ids.map(id => <button key={id} onClick={() => inspect(id)}>{id}</button>)}</span>;
}

function Report({report, inspect}) {
  const finding = f => <div key={f.text}>{f.text} <Refs ids={f.evidence_ids} inspect={inspect}/></div>;
  return <section className="panel report"><div className="section-head"><h2>Investigation report</h2><span className="confidence">{report.confidence} confidence</span></div>
    <h3>{title(report.outcome)}</h3><div className="cause">{report.probable_cause ? finding(report.probable_cause) : "Evidence was insufficient to establish a cause."}</div>
    <h3>Affected services</h3><div className="tags">{report.affected_services.map(s => <code key={s}>{s}</code>)}</div>
    {!!report.observed_symptoms.length && <><h3>Observed symptoms</h3>{report.observed_symptoms.map(finding)}</>}
    {[[ "Alternative hypotheses", report.alternative_hypotheses ], ["Limitations", report.limitations]].map(([label, items]) =>
      items.length > 0 && <React.Fragment key={label}><h3>{label}</h3>{items.map(item => <p key={item}>{item}</p>)}</React.Fragment>)}
    {report.proposed_remediation && <><h3>Proposed remediation</h3><p>{report.proposed_remediation}</p></>}
  </section>;
}

function Approval({proposal, refresh}) {
  const [token, setToken] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, fail] = useState("");
  async function decide(decision) {
    setBusy(true); fail("");
    try {
      await api(`approvals/${proposal.id}/decision`, {method: "POST", headers: {"Content-Type": "application/json", Authorization: "Bearer " + token}, body: JSON.stringify({decision})});
      setToken(""); refresh();
    } catch (e) { fail(e.message); refresh(); }
    finally { setBusy(false); }
  }
  return <section className="panel approval"><div className="section-head"><h2>Operator decision</h2><Status value={proposal.status}/></div>
    <p>Simulated rollback on <b>{proposal.target}</b> · <code>{proposal.deployment_id}</code></p>
    {proposal.status === "pending" ? <><label>Local operator token<input type="password" autoComplete="off" value={token} onChange={e => setToken(e.target.value)}/></label>
      <div className="actions"><button disabled={busy || !token} className="primary" onClick={() => decide("approve")}>Approve rollback</button>
      <button disabled={busy || !token} onClick={() => decide("reject")}>Reject</button></div></> :
      <p>{proposal.effect ? "Rolled back " + proposal.effect.release : "Rollback rejected"} · {proposal.decided_by} · {date(proposal.decided_at)}</p>}
    {error && <p role="alert">{error}</p>}</section>;
}

function Activity({events, inspect}) {
  const results = new Map(events.filter(e => e.type === "tool_result").map(e => [e.payload.call_id, e.payload]));
  return <section className="panel"><h2>Activity</h2><ol className="timeline">{events.filter(e => e.type !== "tool_result").map(e => {
    const p = e.payload, result = results.get(p.call_id);
    return <li key={e.id}><time>{new Date(e.timestamp).toISOString().slice(11,19)} UTC</time>
      {e.type === "tool_call" ? <><b>{p.tool}</b><code>{JSON.stringify(p.arguments)}</code>
        {result ? result.ok ? <><small>{result.evidence_ids.length} observations</small><Refs ids={result.evidence_ids} inspect={inspect}/></> :
        <small>{result.error.code} · {result.error.message}</small> : <small>Awaiting result</small>}</> :
        <b>{title(e.type)}{p.reason || p.status ? " · " + title(p.reason || p.status) : ""}</b>}</li>;
  })}</ol></section>;
}

function Investigation({id, onUpdate}) {
  const [run, setRun] = useState(null), [events, setEvents] = useState([]);
  const [selected, inspect] = useState(null), [error, fail] = useState("");
  const [revision, reload] = useState(0);
  const refresh = () => reload(n => n + 1);
  useEffect(() => {
    let current = true, timer, after = 0, accumulated = [];
    const controller = new AbortController();
    async function poll() {
      const path = "investigations/" + encodeURIComponent(id);
      try {
        const detail = await api(path, {signal: controller.signal});
        const batch = await api(path + "/events?after=" + after, {signal: controller.signal});
        if (!current) return;
        accumulated = accumulated.concat(batch);
        after = accumulated.at(-1)?.id || 0;
        setRun(detail); setEvents(accumulated); fail("");
        if (active(detail.status)) timer = setTimeout(poll, 650);
        else onUpdate();
      } catch (e) { if (current) fail(e.message); }
    }
    poll();
    return () => { current = false; clearTimeout(timer); controller.abort(); };
  }, [id, revision, onUpdate]);
  const observation = run?.evidence.find(e => e.id === selected);
  const show = id => { inspect(id); requestAnimationFrame(() => document.getElementById("evidence-record")?.focus()); };
  return <>{error && <div role="alert">{error} <button onClick={refresh}>Retry</button></div>}
    {run ? <><header><p className="eyebrow">Investigation report</p><div className="headline"><h1>{run.title}</h1><Status value={run.status}/></div><p>{run.incident}</p></header>
      <div className="stats">{[["Provider", run.provider], ["Diagnostic calls", run.metrics.tool_calls ?? events.filter(e => e.type === "tool_call").length], ["Observations", run.evidence.length], ["Duration", run.metrics.duration_ms == null ? "In progress" : run.metrics.duration_ms + " ms"]].map(([label,value]) =>
        <div key={label}><small>{label}</small><strong>{value}</strong></div>)}</div>
      <div className="review"><div>{run.report ? <Report report={run.report} inspect={show}/> : <section className="panel"><h2>{active(run.status) ? "Collecting evidence…" : "Investigation ended"}</h2><p>{run.termination_reason && title(run.termination_reason)}</p></section>}
      {run.approval && <Approval proposal={run.approval} refresh={refresh}/>}
      <section className="panel" tabIndex="-1" id="evidence-record"><div className="section-head"><h2>Evidence inspector</h2><span className="count">{run.evidence.length}</span></div>
        <Refs ids={run.evidence.map(e => e.id)} inspect={show}/>
        {observation ? <dl>{Object.entries(observation).map(([k,v]) => <React.Fragment key={k}><dt>{title(k)}</dt><dd>{String(v)}</dd></React.Fragment>)}</dl> : <p>Select an evidence ID to inspect the collected record.</p>}</section></div>
      <Activity events={events} inspect={show}/></div></> : !error && <p role="status">Loading investigation…</p>}</>;
}

function App() {
  const [scenarios, setScenarios] = useState([]), [runs, setRuns] = useState([]);
  const [id, setId] = useState(route), [error, fail] = useState(""), [revision, reload] = useState(0);
  const refreshHistory = React.useCallback(() => reload(n => n + 1), []);
  useEffect(() => {
    const update = () => setId(route());
    window.addEventListener("popstate", update);
    return () => window.removeEventListener("popstate", update);
  }, []);
  useEffect(() => {
    let current = true;
    Promise.all([api("scenarios"), api("investigations")]).then(([s, r]) => {
      if (current) {setScenarios(s); setRuns(r); fail("");}
    }).catch(e => {if (current) fail(e.message);});
    return () => {current = false;};
  }, [revision]);
  function open(run) {
    history.pushState({}, "", run ? "?run=" + encodeURIComponent(run) : location.pathname);
    setId(run); refreshHistory();
  }
  return <div className="shell"><aside><div className="brand"><span className="brand-mark" aria-hidden="true">◈</span> OpsPilot</div>
    <button className="new" onClick={() => open("")}>＋ New investigation</button>
    <h2 className="nav-label">Run history</h2><nav aria-label="Run history">{runs.length ? runs.map(r =>
      <button key={r.id} className={r.id === id ? "current" : ""} onClick={() => open(r.id)}><strong>{r.title}</strong><small>{date(r.started_at)} · {r.status}</small></button>) : <p>Investigations appear here after intake.</p>}</nav>
    <div className="workspace"><i/>Local workspace</div></aside>
    <main><div className="topbar">Workspace <span>/</span> Investigations</div><div className="content">
    {error && <p role="alert">{error} <button onClick={refreshHistory}>Retry</button></p>}
    {id ? <Investigation key={id} id={id} onUpdate={refreshHistory}/> : <Intake scenarios={scenarios} onStart={open}/>}</div></main></div>;
}

createRoot(document.getElementById("root")).render(<App/>);
