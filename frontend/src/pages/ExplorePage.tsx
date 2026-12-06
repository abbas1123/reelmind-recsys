import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router";
import { api } from "../api/client";
import type { Recommendation, ResourceType } from "../api/types";
import { Segmented } from "../components/Controls";
import { CenterSpinner, ErrorAlert, Notice } from "../components/Feedback";
import { ResourceGrid } from "../components/ResourceCard";
import { ALL_TYPES, langName, TYPE_META } from "../lib/resource";
import { useProfile } from "../state/profile";

const select = "h-10 rounded-full bg-surface-2 px-4 text-sm outline-none ring-1 ring-line focus:ring-2 focus:ring-brand";

export default function ExplorePage() {
  const [params, setParams] = useSearchParams();
  const { profileId } = useProfile();
  const q = params.get("q") ?? "";
  const type = (params.get("type") as ResourceType | null) || null;
  const department = params.get("department") || null;
  const language = params.get("language") || null;
  const mode = (params.get("mode") as "keyword" | "semantic") || "keyword";
  const [text, setText] = useState(q);
  useEffect(() => setText(q), [q]);

  const update = (k: string, v: string | null) => {
    const next = new URLSearchParams(params);
    if (v) next.set(k, v);
    else next.delete(k);
    setParams(next, { replace: true });
  };

  const options = useQuery({ queryKey: ["options"], queryFn: api.options, staleTime: Infinity });
  const health = useQuery({ queryKey: ["health"], queryFn: api.health });
  const search = useQuery({
    queryKey: ["search", q, mode, type, department, language, profileId],
    queryFn: () => api.search(q, { mode, type, department, language, k: 48, user_id: profileId }),
    enabled: q.trim().length > 0,
  });
  const browse = useQuery({
    queryKey: ["browse", type, department, language],
    queryFn: () => api.browse({ type, department, language, limit: 48 }),
    enabled: q.trim().length === 0,
  });
  const items: Recommendation[] | undefined = q
    ? search.data?.results
    : browse.data?.map((r) => ({ resource: r, score: 0, reasons: [], signals: {}, skill_match: null }));
  const active = q ? search : browse;

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-col gap-2">
        <p className="text-sm font-semibold text-brand">Explore the catalogue</p>
        <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">Search every source</h1>
        <p className="max-w-3xl text-text-2">
          Keyword search uses character n-grams (works for English and Chinese titles); semantic search embeds your query with a
          multilingual model and finds resources by meaning, across languages.
        </p>
      </header>

      <form
        role="search"
        className="flex flex-col gap-3 md:flex-row"
        onSubmit={(e) => {
          e.preventDefault();
          update("q", text.trim() || null);
        }}
      >
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-4 top-1/2 size-4 -translate-y-1/2 text-text-3" aria-hidden />
          <input
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="e.g. linear algebra, 机器学习, marketing strategy, data scientist"
            aria-label="Search"
            data-testid="search-input"
            className="h-12 w-full rounded-full bg-surface-2 pl-11 pr-4 text-[15px] outline-none ring-1 ring-line placeholder:text-text-3 focus:ring-2 focus:ring-brand"
          />
        </div>
        <Segmented
          label="Search mode"
          value={mode}
          onChange={(v) => update("mode", v === "keyword" ? null : v)}
          options={[
            { value: "keyword", label: "Keyword" },
            { value: "semantic", label: "Semantic", disabled: !health.data?.semantic_search, testId: "mode-semantic" },
          ]}
        />
      </form>

      <div className="flex flex-wrap gap-2">
        <select aria-label="Resource type" className={select} value={type ?? ""} onChange={(e) => update("type", e.target.value || null)} data-testid="filter-type">
          <option value="">All types</option>
          {ALL_TYPES.filter((t) => options.data?.resource_types[t]).map((t) => (
            <option key={t} value={t}>
              {TYPE_META[t].plural} ({options.data!.resource_types[t].toLocaleString()})
            </option>
          ))}
        </select>
        <select aria-label="Department" className={select} value={department ?? ""} onChange={(e) => update("department", e.target.value || null)}>
          <option value="">All departments</option>
          {options.data?.departments.map((d) => (
            <option key={d} value={d}>
              {d}
            </option>
          ))}
        </select>
        <select aria-label="Language" className={select} value={language ?? ""} onChange={(e) => update("language", e.target.value || null)}>
          <option value="">Any language</option>
          {Object.keys(options.data?.languages ?? {}).map((l) => (
            <option key={l} value={l}>
              {langName(l)}
            </option>
          ))}
        </select>
      </div>

      {!q && <p className="text-sm text-text-3">Browsing the most popular resources by each source&apos;s own signal. Type a query to search.</p>}
      {active.isLoading && <CenterSpinner label={q ? "Searching" : "Loading"} />}
      {active.error && <ErrorAlert error={active.error} onRetry={() => active.refetch()} />}
      {items && items.length === 0 && <Notice title="No results">Try another wording, the semantic mode, or remove filters.</Notice>}
      {items && items.length > 0 && <ResourceGrid items={items} />}
    </div>
  );
}
