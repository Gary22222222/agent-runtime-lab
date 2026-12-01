import "./style.css";
import { chinese, staticCopy } from "./copy";
import { courseEvaluation } from "./course-evaluation";

type Event = {
  sequence: number; turn: number; kind: string; status?: string; tool?: string;
  error_code?: string; related_failure?: number; duration_ms?: number;
  hit_ids?: string[]; revision_ids?: string[];
};
type Trace = { schema_version: 1; events: Event[] };
type Recording = { observations: Array<{ name: string; content: string }> };
type Scenario = {
  id: string; title: string; description: string; replay: string;
  trace: string; answer: string; comparison: string | null; baselineAnswer: string | null;
  baselineReplay?: string;
};
type Metrics = { passed: number; total: number; model_calls: number; tool_calls: number; median_ms: number };
type Evaluation = {
  overall_enabled: Metrics; summary: Record<string, Metrics>;
  tasks: Array<{ id: string; variant: string; trace: string; passed: boolean }>;
};

const escape = (value: unknown): string => String(value).replace(/[&<>"']/g, (char) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char] ?? char);
const element = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const dataUrl = (name: string) => new URL(`data/${name}`, document.baseURI).href;
let isChinese = localStorage.getItem("agent-lab-language") === "zh-CN";
const t = (english: string) => isChinese ? chinese[english] ?? english : english;
let scenarios: Scenario[] = [];
let active: Scenario;
let generation = 0;
let comparison: Trace | null = null;
let current: Trace | null = null;
let difference: number | null = null;
let currentRecording: Recording | null = null;
let baselineRecording: Recording | null = null;

async function load<T>(name: string): Promise<T> {
  const response = await fetch(dataUrl(name));
  if (!response.ok) throw new Error(isChinese ? `无法读取 ${name}。` : `Unable to read ${name}.`);
  return await response.json() as T;
}

function signature(event?: Event): string {
  return JSON.stringify(event && [event.kind, event.tool, event.status, event.error_code, event.hit_ids, event.revision_ids]);
}

function validTrace(trace: Trace): boolean {
  return trace.schema_version === 1 && Array.isArray(trace.events)
    && trace.events.every((event, index) => event && event.sequence === index + 1
      && Number.isInteger(event.turn) && typeof event.kind === "string");
}

function renderTrace(trace: Trace, label: string, answer: string | null, variant: string, recording: Recording | null): string {
  const filter = element<HTMLSelectElement>("filter").value;
  const visible = trace.events.filter((event) => filter === "all" || event.kind === filter);
  const observations = new Map<number, string>();
  let position = 0;
  for (const event of trace.events) {
    if (event.kind !== "tool" || event.status !== "ok") continue;
    const item = recording?.observations[position++];
    if (item && item.name === event.tool) observations.set(event.sequence, item.content);
  }
  const status = variant === "baseline" ? "fail" : "pass";
  const rows = visible.map((event) => {
    const subject = [event.kind, event.tool, event.status].flatMap((value) => value ? [t(value)] : []).join(" · ");
    const details = Object.fromEntries(Object.entries(event).filter(([, value]) => value !== null));
    if (typeof details.duration_ms === "number") details.duration_ms = Number(details.duration_ms.toFixed(2));
    const evidence = observations.get(event.sequence);
    return `<li data-sequence="${event.sequence}" tabindex="-1"><details><summary>
      <span class="mono">#${event.sequence}</span> ${escape(subject)}
      </summary>${evidence ? `<p class="event-meta">${t("Recorded tool observation")}</p><pre>${escape(evidence)}</pre>` : ""}
      <pre>${escape(JSON.stringify(details, null, 2))}</pre></details></li>`;
  }).join("");
  return `<article class="trace-pane" data-variant="${variant}">
    <header class="pane-head"><h3>${escape(label)}</h3>
      <p class="state ${status}">${escape(t(answer ?? "No recorded answer"))}</p></header>
    <ol class="events">${rows || `<li><p class="pane-head">${t("No events match this filter.")}</p></li>`}</ol></article>`;
}

function draw(): void {
  if (!current) return;
  element("panes").innerHTML = [
    comparison && renderTrace(comparison, t("Baseline"), active.baselineAnswer, "baseline", baselineRecording),
    renderTrace(current, comparison ? t("Revision links enabled") : t("Recorded execution"), active.answer, "current", currentRecording),
  ].filter(Boolean).join("");
}

async function select(id: string): Promise<void> {
  const selected = scenarios.find((scenario) => scenario.id === id);
  if (!selected) return;
  const version = ++generation;
  active = selected;
  current = null;
  comparison = null;
  difference = null;
  const panes = element("panes");
  panes.textContent = t("Loading trace…");
  element<HTMLButtonElement>("difference").disabled = true;
  element("scenario-copy").textContent = t(selected.description);
  element("comparison").textContent = "";
  try {
    const pair = await Promise.all([
      load<Trace>(selected.trace),
      selected.comparison ? load<Trace>(selected.comparison) : Promise.resolve(null),
      load<Recording>(selected.replay),
      selected.baselineReplay ? load<Recording>(selected.baselineReplay) : Promise.resolve(null),
    ]);
    if (version !== generation) return;
    if (!validTrace(pair[0]) || (pair[1] && !validTrace(pair[1]))) {
      throw new Error(t("This trace has an unsupported format."));
    }
    [current, comparison, currentRecording, baselineRecording] = pair;
    difference = null;
    if (comparison) {
      const length = Math.max(current.events.length, comparison.events.length);
      for (let index = 0; index < length; index += 1) {
        if (signature(current.events[index]) !== signature(comparison.events[index])) {
          difference = index + 1;
          break;
        }
      }
    }
    element<HTMLButtonElement>("difference").disabled = difference === null;
    element("comparison").textContent = difference ? (isChinese ? `首个可观察差异出现在事件 ${difference}。` : `First observed difference at event ${difference}.`) : "";
    const replay = element<HTMLAnchorElement>("download-replay");
    replay.href = dataUrl(selected.replay);
    replay.download = selected.replay;
    element<HTMLAnchorElement>("download-trace").href = dataUrl(selected.trace);
    element("replay-command").textContent = `uv run agent-lab trace replay ${selected.replay}`;
    draw();
  } catch (error) {
    if (version === generation) panes.textContent = error instanceof Error ? error.message : t("Trace unavailable.");
  }
}

function evaluationView(data: Evaluation): void {
  const rows = Object.entries(data.summary).map(([name, metrics]) => `<tr>
    <th scope="row">${escape(name)}</th><td>${metrics.passed}/${metrics.total}</td>
    <td>${metrics.model_calls}</td><td>${metrics.tool_calls}</td><td>${metrics.median_ms.toFixed(2)} ms</td></tr>`).join("");
  const tasks = data.tasks.map((task) => `<li>${escape(task.id)} · ${escape(task.variant)} ·
    ${task.passed ? t("passed") : t("failed")} · <a href="${escape(dataUrl("evaluation/" + task.trace))}">${t("Trace JSON")}</a></li>`).join("");
  element("evaluation-results").innerHTML = `
    <p class="provenance">${t("Scripted model, synthetic tasks, caching disabled. Timings measure local harness overhead. Live-model results are reported separately once the benchmark is run.")}</p>
    <div class="table-wrap" tabindex="0" aria-label="${t("Scrollable evaluation results")}"><table>
    <thead><tr><th scope="col">${t("Split / mechanism / setting")}</th><th scope="col">${t("Passes")}</th>
    <th scope="col">${t("Model calls")}</th><th scope="col">${t("Tool calls")}</th><th scope="col">${t("Median")}</th></tr></thead>
    <tbody>${rows}</tbody></table></div>
    <details><summary>${t("Per-task results and trace downloads")}</summary><ul>${tasks}</ul></details>
    <p><a href="${escape(dataUrl("evaluation/report.json"))}">${t("Download full evaluation report")}</a></p>
    ${courseEvaluation(isChinese)}`;
}

let evaluationData: Evaluation | undefined;

async function start(): Promise<void> {
  const previousScenario = element<HTMLSelectElement>("scenario")?.value;
  const previousFilter = element<HTMLSelectElement>("filter")?.value;
  const workspace = element("workspace");
  try {
    if (!evaluationData) {
      [scenarios, evaluationData] = await Promise.all([load<Scenario[]>("index.json"), load<Evaluation>("evaluation/report.json")]);
    }
    const evaluation = evaluationData;
    element("hero-checks").textContent = `${evaluation.overall_enabled.passed}/${evaluation.overall_enabled.total}`;
    element("hero-replays").textContent = String(scenarios.length);
    workspace.innerHTML = `<div class="controls">
      <label>${t("Scenario")}<select id="scenario">${scenarios.map((s) => `<option value="${escape(s.id)}">${escape(t(s.title))}</option>`).join("")}</select></label>
      <label>${t("Event type")}<select id="filter"><option value="all">${t("All events")}</option><option value="model">${t("Model")}</option>
        <option value="tool">${t("Tool")}</option><option value="approval">${t("Approval")}</option><option value="finish">${t("Finish")}</option></select></label>
      <button id="difference" type="button" disabled>${t("Jump to first difference")}</button></div>
      <p class="scenario-copy" id="scenario-copy"></p><p class="comparison" id="comparison" role="status"></p>
      <div class="panes" id="panes"></div>
      <div class="downloads"><a id="download-trace" download>${t("Download trace")}</a><a id="download-replay">${t("Download related replay")}</a></div>
      <details><summary>${t("Replay the downloaded example")}</summary><pre><code id="replay-command"></code></pre></details>`;
    element<HTMLSelectElement>("scenario").addEventListener("change", (event) =>
      void select((event.currentTarget as HTMLSelectElement).value));
    element<HTMLSelectElement>("filter").addEventListener("change", draw);
    element("difference").addEventListener("click", () => {
      element<HTMLSelectElement>("filter").value = "all";
      draw();
      const row = document.querySelector<HTMLLIElement>(`[data-variant="current"] li[data-sequence="${difference}"]`);
      if (!row) return;
      const detail = row.querySelector("details");
      if (detail) detail.open = true;
      row.classList.add("highlight");
      row.focus();
    });
    evaluationView(evaluation);
    const scenario = element<HTMLSelectElement>("scenario");
    scenario.value = previousScenario ?? scenarios[0]?.id ?? "";
    element<HTMLSelectElement>("filter").value = previousFilter ?? "all";
    await select(scenario.value);
  } catch {
    workspace.textContent = t("The demo data could not be loaded. Refresh the page to retry.");
  } finally {
    workspace.setAttribute("aria-busy", "false");
  }
}

function setLanguage(): void {
  document.documentElement.lang = isChinese ? "zh-CN" : "en";
  for (const node of document.querySelectorAll<HTMLElement>("[data-copy]")) {
    node.textContent = staticCopy[Number(node.dataset.copy)][isChinese ? 1 : 0];
  }
  document.querySelector("nav")?.setAttribute("aria-label", isChinese ? "主导航" : "Main navigation");
  document.querySelector(".hero-metrics")?.setAttribute("aria-label", isChinese ? "已验证的离线覆盖" : "Verified offline coverage");
  const button = element("language");
  button.textContent = isChinese ? "English" : "中文";
  button.lang = isChinese ? "en" : "zh-CN";
  button.setAttribute("aria-label", isChinese ? "Switch to English" : "Switch to Chinese");
}

element("language").addEventListener("click", () => {
  isChinese = !isChinese;
  localStorage.setItem("agent-lab-language", isChinese ? "zh-CN" : "en");
  setLanguage();
  void start();
});
setLanguage();
void start();
