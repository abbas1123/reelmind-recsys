import { useQuery } from "@tanstack/react-query";
import { Award, Database, Gauge, TrendingUp, Users } from "lucide-react";
import { useMemo, useState, type ReactNode } from "react";
import { Bar, BarChart, CartesianGrid, ErrorBar, LabelList, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../api/client";
import type { DatasetReport, EdaSummary, EvaluationReport, OuladReport } from "../api/types";
import { Segmented } from "../components/Controls";
import { CenterSpinner, ErrorAlert, Notice } from "../components/Feedback";
import { TYPE_META } from "../lib/resource";
import type { ResourceType } from "../api/types";

const fmt = (v: number | null | undefined, d = 4) => (v === null || v === undefined || Number.isNaN(v) ? "—" : v.toFixed(d));
const pct = (v: number | null | undefined, d = 1) => (v === null || v === undefined ? "—" : `${(v * 100).toFixed(d)}%`);
const signedPct = (x: number) => `${x >= 0 ? "+" : "−"}${Math.abs(x * 100).toFixed(1)}%`;
const VIZ = ["var(--viz-1)", "var(--viz-2)", "var(--viz-3)", "var(--viz-4)"];
const axisTick = { fill: "var(--viz-text-2)", fontSize: 12 };
const th = "py-3 pr-4 text-left text-xs font-semibold uppercase tracking-wider text-text-3";
const td = "py-3 pr-4 text-sm tabular";

type Tab = "models" | "data" | "oulad";

export default function InsightsPage() {
  const [tab, setTab] = useState<Tab>("models");
  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-col gap-3">
        <p className="text-sm font-semibold text-brand">Insights</p>
        <h1 className="text-3xl font-extrabold tracking-tight sm:text-5xl">Evidence behind the recommendations</h1>
        <p className="max-w-3xl text-text-2">
          Every number on this page is read unchanged from the JSON reports in <code className="rounded bg-surface-2 px-1.5 py-0.5 text-[13px]">artifacts/reports/</code>,
          written by the training, catalogue and analytics commands.
        </p>
        <Segmented
          label="Insights section"
          value={tab}
          onChange={setTab}
          options={[
            { value: "models", label: "Model evaluation", testId: "tab-models" },
            { value: "data", label: "Datasets & provenance", testId: "tab-data" },
            { value: "oulad", label: "Learning analytics (OULAD)", testId: "tab-oulad" },
          ]}
        />
      </header>
      {tab === "models" && <ModelsTab />}
      {tab === "data" && <DataTab />}
      {tab === "oulad" && <OuladTab />}
    </div>
  );
}

function Card({ title, caption, aside, children, className = "" }: { title: string; caption?: ReactNode; aside?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`flex flex-col gap-5 rounded-3xl bg-surface-1 p-5 ring-1 ring-line sm:p-7 ${className}`} aria-label={title}>
      <header className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="max-w-3xl">
          <h2 className="text-lg font-bold tracking-tight">{title}</h2>
          {caption && <div className="mt-1 text-sm leading-relaxed text-text-3">{caption}</div>}
        </div>
        {aside}
      </header>
      {children}
    </section>
  );
}

function ChartTooltip({ active, payload, label }: {
  active?: boolean;
  payload?: Array<{ name: string; value: number; color: string; payload: Record<string, unknown> }>;
  label?: string | number;
}) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-xl bg-surface-3 px-3 py-2 text-xs shadow-2xl ring-1 ring-line-strong">
      <p className="mb-1 font-semibold text-text">{label}</p>
      {payload.map((p) => (
        <p key={p.name} className="flex items-center gap-2 text-text-2">
          <span className="inline-block size-2 rounded-full" style={{ background: p.color }} />
          {p.name} <span className="font-semibold text-text tabular">{fmt(p.value)}</span>
          {Array.isArray(p.payload.ci) && (
            <span className="tabular text-text-3">
              CI [{fmt((p.payload.ci as number[])[0])}, {fmt((p.payload.ci as number[])[1])}]
            </span>
          )}
        </p>
      ))}
    </div>
  );
}

function Kpis({ items }: { items: { k: string; v: string; s: string; icon: typeof Award }[] }) {
  return (
    <section className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5" data-testid="stat-tiles" aria-label="Key figures">
      {items.map(({ k, v, s, icon: Icon }, i) => (
        <div key={k} className={`relative overflow-hidden rounded-3xl p-5 ring-1 ring-line ${i === 0 ? "bg-brand text-white ring-0" : "bg-surface-1"}`}>
          <Icon className={`size-5 ${i === 0 ? "text-white/80" : "text-text-3"}`} aria-hidden />
          <p className={`mt-4 text-xs font-semibold uppercase tracking-wider ${i === 0 ? "text-white/80" : "text-text-3"}`}>{k}</p>
          <p className="mt-1 truncate text-3xl font-extrabold tracking-tight tabular">{v}</p>
          <p className={`mt-1 text-xs ${i === 0 ? "text-white/80" : "text-text-3"}`}>{s}</p>
        </div>
      ))}
    </section>
  );
}

// ------------------------------------------------------------------ models
function ModelsTab() {
  const report = useQuery({ queryKey: ["evaluation"], queryFn: api.evaluation, retry: false });
  const eda = useQuery({ queryKey: ["eda"], queryFn: api.eda, retry: false });
  if (report.isLoading) return <CenterSpinner label="Loading evaluation report" />;
  if (report.error || !report.data) return <ErrorAlert error={report.error ?? "No report"} onRetry={() => report.refetch()} />;
  return <ModelReport r={report.data} eda={eda.data} />;
}

function ModelReport({ r, eda }: { r: EvaluationReport; eda: EdaSummary | undefined }) {
  const metric = r.protocol.primary_metric;
  const k0 = Math.min(...r.protocol.k_values);
  const kmax = Math.max(...r.protocol.k_values);
  const order = r.selection.ranking.map((x) => String(x.model)).filter((n) => r.models[n]?.test);
  const models = r.models;
  const selected = r.selection.selected;
  const [coldSplit, setColdSplit] = useState<"test" | "val">("test");
  const hybridParams = models.hybrid?.best_params as { cf?: string; cb?: string; weights?: Record<string, Record<string, number>> } | undefined;

  const barData = useMemo(
    () =>
      order.map((name) => {
        const t = models[name].test!;
        const ci = t.ci95?.[metric];
        const v = t.metrics[metric];
        return { model: name === selected ? `${name} ★` : name, value: v, ci, err: ci ? [v - ci[0], ci[1] - v] : [0, 0] };
      }),
    [order, models, metric, selected],
  );

  const coldModels = ["hybrid", "popularity", hybridParams?.cf, hybridParams?.cb].filter((m): m is string => !!m && !!models[m]);
  const coldKey = coldSplit === "test" ? "test_cold" : "val_cold";
  const coldTasks = Object.keys(models.hybrid?.[coldKey] ?? {}).sort((a, b) => Number(a.split("n").pop()) - Number(b.split("n").pop()));
  const coldData = coldTasks.map((task) => {
    const row: Record<string, number> = { n: Number(task.split("n").pop()) };
    coldModels.forEach((m) => {
      const v = (models[m][coldKey] as Record<string, { metrics: Record<string, number> }> | undefined)?.[task]?.metrics[metric];
      if (v !== undefined) row[m] = v;
    });
    return row;
  });
  const coldUsers = coldTasks.length ? r.protocol.tasks[coldTasks[0]] : 0;
  const best = models[selected].test!;
  const runnerUp = order.find((n) => n !== selected);
  const lift = runnerUp ? best.metrics[metric] / models[runnerUp].test!.metrics[metric] - 1 : 0;
  const pop = models.popularity?.test?.metrics[metric];
  const skipped = Object.entries(models).filter(([, e]) => e.skipped);

  return (
    <div className="flex flex-col gap-6">
      <p className="max-w-3xl text-text-2">
        Collaborative and content models trained on real MOOCCubeX enrolments (implicit feedback: an enrolment = 1, never treated as a
        “like”). Global temporal split; hyper-parameters chosen on validation, reported once on test. Seed {r.seed},{" "}
        {(r.total_seconds / 60).toFixed(1)} min on CPU, generated {new Date(r.generated_at).toLocaleString("en-GB")}.
      </p>
      {r.quick_mode && <Notice title="Quick mode">Only one configuration per model was tried. Run the full `recsys train`.</Notice>}

      <Kpis
        items={[
          { k: "Selected model", v: selected, s: `by validation ${metric}`, icon: Award },
          { k: `Test ${metric}`, v: fmt(best.metrics[metric]), s: best.ci95?.[metric] ? `95% CI ${fmt(best.ci95[metric][0], 3)}–${fmt(best.ci95[metric][1], 3)}` : "", icon: Gauge },
          { k: `vs ${runnerUp ?? "—"}`, v: runnerUp ? signedPct(lift) : "—", s: "relative test lift", icon: TrendingUp },
          { k: "vs popularity", v: pop ? signedPct(best.metrics[metric] / pop - 1) : "—", s: "the baseline to beat", icon: TrendingUp },
          { k: "Warm test students", v: (r.protocol.tasks.test_warm ?? 0).toLocaleString(), s: `${r.dataset.n_interactions.toLocaleString()} enrolments`, icon: Users },
        ]}
      />

      <div className="grid gap-6 xl:grid-cols-[1.25fr_1fr]">
        <Card title={`Test ${metric} by model`} caption={`Warm students, sorted by the validation score used for selection. Whiskers: 95% bootstrap CI. ★ = selected.`}>
          <div className="h-[420px] w-full" data-testid="ndcg-chart">
            <ResponsiveContainer>
              <BarChart data={barData} layout="vertical" margin={{ left: 0, right: 24, top: 4, bottom: 4 }} barCategoryGap={8}>
                <CartesianGrid horizontal={false} stroke="var(--viz-grid)" />
                <XAxis type="number" tick={axisTick} stroke="var(--viz-grid)" tickLine={false} />
                <YAxis type="category" dataKey="model" tick={axisTick} width={136} stroke="var(--viz-grid)" tickLine={false} />
                <Tooltip content={<ChartTooltip />} cursor={{ fill: "var(--viz-grid)", opacity: 0.5 }} />
                <Bar dataKey="value" name={`test ${metric}`} fill="var(--viz-1)" radius={[0, 6, 6, 0]} maxBarSize={22}>
                  <ErrorBar dataKey="err" width={5} stroke="var(--viz-text-2)" strokeWidth={1} direction="x" />
                  <LabelList dataKey="value" position="insideLeft" offset={10} formatter={(v: unknown) => fmt(Number(v), 3)} fill="#ffffff" fontSize={11} fontWeight={600} />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card
          title={`Cold start: ${metric} as enrolments arrive`}
          caption={<>New students; their first <em>n</em> real enrolments are revealed and the rest predicted. {coldUsers} students.</>}
          aside={<Segmented label="Cold-start split" size="sm" value={coldSplit} onChange={setColdSplit} options={[{ value: "test", label: "Test" }, { value: "val", label: "Validation" }]} />}
        >
          <div className="h-[360px] w-full" data-testid="cold-chart">
            {coldData.length ? (
              <ResponsiveContainer>
                <LineChart data={coldData} margin={{ left: 0, right: 16, top: 4, bottom: 18 }}>
                  <CartesianGrid vertical={false} stroke="var(--viz-grid)" />
                  <XAxis dataKey="n" type="number" domain={[0, "dataMax"]} ticks={coldData.map((d) => d.n)} tick={axisTick} stroke="var(--viz-grid)" tickLine={false}
                    label={{ value: "enrolments revealed", position: "insideBottom", offset: -12, fill: "var(--viz-text-2)", fontSize: 12 }} />
                  <YAxis tick={axisTick} stroke="var(--viz-grid)" width={44} tickLine={false} />
                  <Tooltip content={<ChartTooltip />} labelFormatter={(n) => `${n} enrolments revealed`} />
                  <Legend verticalAlign="top" height={32} iconType="circle" formatter={(v: string) => <span style={{ color: "var(--viz-text-2)", fontSize: 12 }}>{v}</span>} />
                  {coldModels.map((m, i) => (
                    <Line key={m} type="monotone" dataKey={m} name={m} stroke={VIZ[i]} strokeWidth={2.5} dot={{ r: 4, strokeWidth: 2, fill: VIZ[i], stroke: "var(--viz-surface)" }} />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <p className="text-sm text-text-3">No cold-start tasks in this report.</p>
            )}
          </div>
        </Card>
      </div>

      <Card title="All ranking metrics · test split" caption={`Beyond-accuracy columns use top-${k0} lists. ILD over discipline vectors; novelty = mean −log₂ of a course's popularity share.`}>
        <div className="-mx-5 overflow-x-auto px-5 sm:-mx-7 sm:px-7">
          <table className="w-full min-w-[960px]" data-testid="metrics-table">
            <thead className="border-b border-line">
              <tr>
                {["Model", "Family", `val ${metric}`, `test ${metric}`, "95% CI", `P@${k0}`, `R@${kmax}`, `MAP@${k0}`, `HR@${k0}`, `Cov@${k0}`, `ILD@${k0}`, `Nov@${k0}`].map((h) => (
                  <th key={h} className={th}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {order.map((name) => {
                const e = models[name];
                const t = e.test!;
                const ci = t.ci95?.[metric];
                const sel = name === selected;
                return (
                  <tr key={name} className={`border-b border-line last:border-0 ${sel ? "bg-white/[0.04]" : ""}`} data-testid={`row-${name}`}>
                    <td className="py-3 pr-4 text-sm font-semibold">
                      {name}
                      {sel && <span className="ml-2 rounded-full bg-brand px-2 py-0.5 text-[10px] font-bold uppercase text-white">selected</span>}
                    </td>
                    <td className="py-3 pr-4 text-sm text-text-3">{e.family}</td>
                    <td className={`${td} text-text-2`}>{fmt(e.val?.metrics[metric])}</td>
                    <td className={`${td} font-bold ${sel ? "text-brand" : ""}`}>{fmt(t.metrics[metric])}</td>
                    <td className={`${td} text-text-3`}>{ci ? `${fmt(ci[0], 3)}–${fmt(ci[1], 3)}` : "—"}</td>
                    <td className={td}>{fmt(t.metrics[`precision@${k0}`])}</td>
                    <td className={td}>{fmt(t.metrics[`recall@${kmax}`])}</td>
                    <td className={td}>{fmt(t.metrics[`map@${k0}`])}</td>
                    <td className={td}>{fmt(t.metrics[`hit_rate@${k0}`])}</td>
                    <td className={td}>{fmt(t.beyond[`coverage@${k0}`], 3)}</td>
                    <td className={td}>{fmt(t.beyond[`ild@${k0}`], 3)}</td>
                    <td className={td}>{fmt(t.beyond[`novelty@${k0}`], 2)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        {skipped.length > 0 && (
          <p className="text-xs text-text-3">
            Skipped: {skipped.map(([n, e]) => `${n} (${e.skipped})`).join("; ")}
          </p>
        )}
      </Card>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {hybridParams?.weights && (
          <Card title="Hybrid weights" caption={<>w<sub>cf</sub>·{hybridParams.cf} + w<sub>cb</sub>·{hybridParams.cb} + w<sub>pop</sub>·trending, min–max normalised per student, switched by history length.</>}>
            <table className="w-full">
              <thead className="border-b border-line">
                <tr>{["Bucket", "w_cf", "w_cb", "w_pop"].map((h) => <th key={h} className={th}>{h}</th>)}</tr>
              </thead>
              <tbody>
                {Object.entries(hybridParams.weights).map(([b, w]) => (
                  <tr key={b} className="border-b border-line last:border-0">
                    <td className="py-3 pr-4 text-sm font-semibold capitalize">{b}</td>
                    {(["cf", "cb", "pop"] as const).map((c, i) => (
                      <td key={c} className={td}>
                        <span className="inline-flex items-center gap-2">
                          <span className="inline-block h-2 rounded-full" style={{ width: `${Math.max((w[c] ?? 0) * 56, 2)}px`, background: VIZ[i] }} aria-hidden />
                          {(w[c] ?? 0).toFixed(1)}
                        </span>
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        )}
        <Card title="Robustness: per-student temporal split" caption="Optimistic protocol (other students' future enrolments leak into training). Comparison only; never used for selection.">
          <table className="w-full">
            <thead className="border-b border-line">
              <tr>{["Model", metric, `recall@${kmax}`, "Students"].map((h) => <th key={h} className={th}>{h}</th>)}</tr>
            </thead>
            <tbody>
              {order.map((n) => (
                <tr key={n} className="border-b border-line last:border-0">
                  <td className="py-3 pr-4 text-sm font-semibold">{n}</td>
                  <td className={td}>{fmt(models[n].secondary_test?.metrics[metric])}</td>
                  <td className={td}>{fmt(models[n].secondary_test?.metrics[`recall@${kmax}`])}</td>
                  <td className={`${td} text-text-3`}>{models[n].secondary_test?.n_users.toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      </div>

      {eda && (
        <Card
          title="Behaviour data: MOOCCubeX subset"
          caption={`${eda.n_interactions.toLocaleString()} enrolments of ${eda.n_users.toLocaleString()} students on ${eda.n_items_catalog.toLocaleString()} courses · sparsity ${(eda.sparsity * 100).toFixed(3)}% · median ${eda.interactions_per_user.median} courses per student · popularity Gini ${eda.item_popularity_gini.toFixed(3)} · ${eda.time_range.min} → ${eda.time_range.max}`}
          aside={<Database className="size-5 text-text-3" aria-hidden />}
        >
          {eda.adapter_info?.filtering_steps && (
            <div className="flex flex-col gap-2">
              <p className="text-sm text-text-2">
                Reproducible subset ({eda.adapter_info.feedback}). Filtering steps, in order:
              </p>
              <table className="w-full max-w-xl" data-testid="filtering-steps">
                <tbody>
                  {Object.entries(eda.adapter_info.filtering_steps).map(([k, v]) => (
                    <tr key={k} className="border-b border-line last:border-0">
                      <td className="py-2 pr-4 text-sm text-text-2">{k.replaceAll("_", " ")}</td>
                      <td className={`${td} text-right font-semibold`}>{Number(v).toLocaleString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {eda.adapter_info.rules && (
                <p className="text-xs text-text-3">
                  Rules: {Object.entries(eda.adapter_info.rules).map(([k, v]) => `${k} = ${Array.isArray(v) ? v.join("–") : String(v)}`).join(" · ")}
                </p>
              )}
            </div>
          )}
          <div className="grid gap-3 md:grid-cols-2">
            {(eda.charts ?? []).map((c) => (
              <img key={c} src={`/api/model/eda/charts/${c}.png`} alt={`EDA chart: ${c.replaceAll("_", " ")}`} className="w-full rounded-2xl bg-[#fcfcfb]" loading="lazy" />
            ))}
          </div>
        </Card>
      )}

      <Card title="Limitations">
        <ol className="grid gap-x-10 gap-y-3 md:grid-cols-2" lang="az">
          {r.limitations.map((l, i) => (
            <li key={l} className="flex gap-3 text-sm leading-relaxed text-text-2">
              <span className="grid size-6 shrink-0 place-items-center rounded-full bg-surface-3 text-xs font-bold text-text">{i + 1}</span>
              {l}
            </li>
          ))}
        </ol>
      </Card>
    </div>
  );
}

// ------------------------------------------------------------------ datasets
function DataTab() {
  const q = useQuery({ queryKey: ["dataset-report"], queryFn: api.datasetReport, retry: false });
  if (q.isLoading) return <CenterSpinner label="Loading dataset report" />;
  if (q.error || !q.data) return <ErrorAlert error={q.error ?? "No report"} onRetry={() => q.refetch()} />;
  return <DataReport r={q.data} />;
}

function DataReport({ r }: { r: DatasetReport }) {
  const byType = Object.entries(r.by_type).map(([t, n]) => ({ type: TYPE_META[t as ResourceType]?.plural ?? t, n }));
  return (
    <div className="flex flex-col gap-6">
      <Kpis
        items={[
          { k: "Resources", v: r.n_resources.toLocaleString(), s: `${Object.keys(r.sources).length} sources`, icon: Database },
          { k: "Duplicates dropped", v: r.duplicates_dropped.toLocaleString(), s: "same resource id", icon: Database },
          { k: "Prerequisite edges", v: (r.derived.prerequisite_edges ?? 0).toLocaleString(), s: "MOOCCubeX concept graph", icon: Database },
          { k: "O*NET requirement rows", v: (r.derived.onet_requirements_rows ?? 0).toLocaleString(), s: "skills, knowledge, tech", icon: Database },
          { k: "University catalogue", v: r.university_catalog.status === "imported" ? `${r.university_catalog.accepted_rows}` : "—", s: r.university_catalog.status.replaceAll("_", " "), icon: Database },
        ]}
      />
      <Card title="Resources by type" caption={`Generated ${new Date(r.generated_at).toLocaleString("en-GB")}. ${r.identity_policy}`}>
        <div className="h-[300px] w-full">
          <ResponsiveContainer>
            <BarChart data={byType} layout="vertical" margin={{ left: 0, right: 40, top: 4, bottom: 4 }}>
              <CartesianGrid horizontal={false} stroke="var(--viz-grid)" />
              <XAxis type="number" tick={axisTick} stroke="var(--viz-grid)" tickLine={false} />
              <YAxis type="category" dataKey="type" tick={axisTick} width={150} stroke="var(--viz-grid)" tickLine={false} />
              <Bar dataKey="n" name="resources" fill="var(--viz-2)" radius={[0, 6, 6, 0]} maxBarSize={22}>
                <LabelList dataKey="n" position="right" fill="var(--viz-text-2)" fontSize={11} formatter={(v: unknown) => Number(v).toLocaleString()} />
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Card>
      {Object.entries(r.sources).map(([key, s]) => (
        <Card key={key} title={s.label} caption={s.license ? `Licence: ${s.license}` : undefined}>
          {s.limitations && <p className="text-sm text-text-2"><span className="font-semibold text-text">Limitations: </span>{s.limitations}</p>}
          {Object.keys(s.types).length > 0 && (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[720px]">
                <thead className="border-b border-line">
                  <tr>
                    <th className={th}>Type</th>
                    <th className={th}>Rows</th>
                    <th className={th}>Missing description</th>
                    <th className={th}>Missing year</th>
                    <th className={th}>Missing URL</th>
                    <th className={th}>Languages</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(s.types).map(([t, st]) => (
                    <tr key={t} className="border-b border-line last:border-0">
                      <td className="py-3 pr-4 text-sm font-semibold">{TYPE_META[t as ResourceType]?.label ?? t}</td>
                      <td className={td}>{st.rows.toLocaleString()}</td>
                      <td className={td}>{pct(st.missing.description / st.rows)}</td>
                      <td className={td}>{pct(st.missing.year / st.rows)}</td>
                      <td className={td}>{pct(st.missing.url / st.rows)}</td>
                      <td className="py-3 pr-4 text-xs text-text-3">{Object.entries(st.languages).map(([l, n]) => `${l} ${n}`).join(" · ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {s.build && (
            <details className="text-sm text-text-3">
              <summary className="cursor-pointer font-semibold text-text-2">Build and filtering details</summary>
              <pre className="mt-2 max-h-80 overflow-auto rounded-2xl bg-surface-2 p-4 text-xs leading-relaxed">{JSON.stringify(s.build, null, 2)}</pre>
            </details>
          )}
        </Card>
      ))}
    </div>
  );
}

// ------------------------------------------------------------------ OULAD
function OuladTab() {
  const q = useQuery({ queryKey: ["oulad"], queryFn: api.oulad, retry: false });
  if (q.isLoading) return <CenterSpinner label="Loading analytics report" />;
  if (q.error || !q.data) return <ErrorAlert error={q.error ?? "No report"} onRetry={() => q.refetch()} />;
  return <OuladView r={q.data} />;
}

function OuladView({ r }: { r: OuladReport }) {
  const t = r.test;
  const imp = r.permutation_importance_test.slice(0, 10).map((x) => ({ feature: x.feature, value: x.auc_drop }));
  const quart = r.insights.at_risk_by_activity_quartile ?? [];
  return (
    <div className="flex flex-col gap-6">
      <p className="max-w-3xl text-text-2">
        {r.question}. Trained on presentations 2013B/2013J, tuned on {r.dataset.split.val_presentations.join(", ")}, tested once on{" "}
        {r.dataset.split.test_presentations.join(", ")}. Demographics ({r.excluded_features.join(", ")}) are excluded from the model and used only
        for the fairness audit. Separate from the recommender: OULAD students are never linked to MOOCCubeX students or app users.
      </p>
      <Kpis
        items={[
          { k: "Test ROC-AUC", v: fmt(t.roc_auc, 3), s: t.roc_auc_ci95 ? `95% CI ${fmt(t.roc_auc_ci95[0], 3)}–${fmt(t.roc_auc_ci95[1], 3)}` : "", icon: Gauge },
          { k: "Majority baseline", v: fmt(r.models.majority_baseline?.test.roc_auc, 3), s: "ROC-AUC", icon: TrendingUp },
          { k: "Recall (at-risk)", v: pct(t.recall), s: `precision ${pct(t.precision)}`, icon: Users },
          { k: "Model", v: r.selected.model.replaceAll("_", " "), s: r.selected.rule, icon: Award },
          { k: "Students", v: r.dataset.students_modelled.toLocaleString(), s: `${pct(r.dataset.at_risk_share)} fail/withdraw`, icon: Users },
        ]}
      />
      <div className="grid gap-6 xl:grid-cols-2">
        <Card title="What drives the prediction" caption="Permutation importance on the test presentation: drop in ROC-AUC when a feature is shuffled.">
          <div className="h-[360px] w-full">
            <ResponsiveContainer>
              <BarChart data={imp} layout="vertical" margin={{ left: 0, right: 30, top: 4, bottom: 4 }}>
                <CartesianGrid horizontal={false} stroke="var(--viz-grid)" />
                <XAxis type="number" tick={axisTick} stroke="var(--viz-grid)" tickLine={false} />
                <YAxis type="category" dataKey="feature" tick={axisTick} width={190} stroke="var(--viz-grid)" tickLine={false} />
                <Tooltip content={<ChartTooltip />} cursor={{ fill: "var(--viz-grid)", opacity: 0.5 }} />
                <Bar dataKey="value" name="AUC drop" fill="var(--viz-3)" radius={[0, 6, 6, 0]} maxBarSize={20} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
        <Card title="At-risk rate by early activity" caption="Students grouped by VLE clicks in the first weeks (descriptive, all presentations).">
          <table className="w-full">
            <thead className="border-b border-line">
              <tr>{["Quartile", "Students", "At-risk rate", "Median clicks"].map((h) => <th key={h} className={th}>{h}</th>)}</tr>
            </thead>
            <tbody>
              {quart.map((q) => (
                <tr key={String(q.quartile)} className="border-b border-line last:border-0">
                  <td className="py-3 pr-4 text-sm font-semibold">{q.quartile}</td>
                  <td className={td}>{Number(q.students).toLocaleString()}</td>
                  <td className={td}>{pct(Number(q.at_risk_rate))}</td>
                  <td className={td}>{q.median_clicks}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      </div>
      <Card title="Fairness audit (test)" caption="Recall and false-positive rate per group. Large gaps mean the alert treats groups differently and must be reviewed before any use.">
        <div className="grid gap-4 lg:grid-cols-2">
          {Object.entries(r.fairness_audit_test).map(([attr, rows]) => (
            <div key={attr} className="overflow-x-auto">
              <p className="mb-1 text-xs font-semibold uppercase tracking-wider text-text-3">{attr.replaceAll("_", " ")}</p>
              <table className="w-full min-w-[420px]">
                <thead className="border-b border-line">
                  <tr>{["Group", "n", "At-risk", "Flagged", "Recall", "FPR"].map((h) => <th key={h} className={th}>{h}</th>)}</tr>
                </thead>
                <tbody>
                  {rows.map((g) => (
                    <tr key={String(g.group)} className="border-b border-line last:border-0">
                      <td className="py-2 pr-4 text-sm font-semibold">{g.group}</td>
                      <td className={td}>{Number(g.n).toLocaleString()}</td>
                      <td className={td}>{pct(Number(g.at_risk_rate))}</td>
                      <td className={td}>{pct(Number(g.flagged_rate))}</td>
                      <td className={td}>{pct(Number(g.recall))}</td>
                      <td className={td}>{pct(Number(g.false_positive_rate))}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ))}
        </div>
      </Card>
      <Card title="Limitations">
        <p className="text-sm leading-relaxed text-text-2">{r.limitations}</p>
        <p className="text-xs text-text-3">Licence: {r.dataset.license}</p>
      </Card>
    </div>
  );
}
