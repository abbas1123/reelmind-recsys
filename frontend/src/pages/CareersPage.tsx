import { useQuery } from "@tanstack/react-query";
import { Flame, Target } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { api } from "../api/client";
import type { GapItem } from "../api/types";
import { CenterSpinner, ErrorAlert, Notice } from "../components/Feedback";
import { ResourceCard } from "../components/ResourceCard";
import { careerTitle, resourceHref } from "../lib/resource";
import { useProfile } from "../state/profile";

function GapRow({ g }: { g: GapItem }) {
  return (
    <li className="flex flex-col gap-3 rounded-2xl bg-surface-1 p-4 ring-1 ring-line" data-testid="gap-row" data-have={g.have}>
      <div className="flex flex-wrap items-center gap-3">
        <span className={`grid size-6 place-items-center rounded-full text-xs font-bold ${g.have ? "bg-[#3ddc97]/20 text-[#3ddc97]" : "bg-surface-3 text-text-3"}`} aria-hidden>
          {g.have ? "✓" : "·"}
        </span>
        <span className="text-sm font-semibold">{g.name}</span>
        <span className="rounded-full bg-surface-3 px-2 py-0.5 text-[11px] text-text-2">{g.kind}</span>
        {g.hot_technology && (
          <span className="inline-flex items-center gap-1 rounded-full bg-[#e0567a]/15 px-2 py-0.5 text-[11px] font-semibold text-[#ff8aa5]">
            <Flame className="size-3" aria-hidden /> Hot technology
          </span>
        )}
        {g.importance !== null && (
          <span className="ml-auto flex items-center gap-2 text-xs text-text-3">
            importance
            <span className="inline-block h-1.5 w-20 overflow-hidden rounded-full bg-surface-3">
              <span className="block h-full rounded-full bg-brand" style={{ width: `${(g.importance / 5) * 100}%` }} />
            </span>
            <span className="tabular">{g.importance.toFixed(1)}/5</span>
          </span>
        )}
        {g.have && g.your_level && <span className="text-xs text-text-3">your level {g.your_level}/5</span>}
      </div>
      {g.resources && g.resources.length > 0 && (
        <div className="grid gap-2 md:grid-cols-3">
          {g.resources.map((r) => (
            <ResourceCard key={r.resource.resource_id} rec={r} showFeedback={false} />
          ))}
        </div>
      )}
    </li>
  );
}

export default function CareersPage() {
  const { profile, profileId } = useProfile();
  const options = useQuery({ queryKey: ["options"], queryFn: api.options, staleTime: Infinity });
  const careers = useQuery({
    queryKey: ["recs", "careers", profileId],
    queryFn: () => api.recommendations(profileId!, { type: "career", k: 12 }),
    enabled: profileId !== null,
  });
  const goals = profile?.profile.career_goals ?? [];
  const [selected, setSelected] = useState<string | null>(null);
  const target = selected ?? goals[0] ?? careers.data?.[0]?.resource.resource_id ?? null;
  const gap = useQuery({
    queryKey: ["recs", "gap", profileId, target],
    queryFn: () => api.skillGap(profileId!, target!),
    enabled: profileId !== null && !!target,
  });

  if (careers.isLoading) return <CenterSpinner label="Matching careers" />;
  if (careers.error) return <ErrorAlert error={careers.error} onRetry={() => careers.refetch()} />;

  return (
    <div className="flex flex-col gap-8">
      <header className="flex flex-col gap-2">
        <p className="text-sm font-semibold text-brand">Career paths</p>
        <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">Where your studies can lead</h1>
        <p className="max-w-3xl text-text-2">
          Occupations from O*NET 31.0 ranked against your profile. The skill gap compares your declared skills with the skills,
          knowledge areas (importance ≥ 3 of 5) and technologies O*NET lists for the occupation, and suggests where to learn each.
          O*NET describes the U.S. labour market.
        </p>
      </header>

      {goals.length > 0 && (
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-semibold uppercase tracking-wider text-text-3">Your goals</span>
          {goals.map((g) => (
            <button
              key={g}
              type="button"
              onClick={() => setSelected(g)}
              aria-pressed={target === g}
              className={`rounded-full px-3 py-1.5 text-sm font-semibold ${target === g ? "bg-white text-black" : "bg-surface-2 text-text-2 ring-1 ring-line"}`}
            >
              {careerTitle(g, options.data?.careers)}
            </button>
          ))}
        </div>
      )}

      <section className="flex flex-col gap-3" aria-label="Recommended careers">
        <h2 className="text-xl font-bold tracking-tight">Recommended for you</h2>
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {careers.data!.map((rec) => (
            <div key={rec.resource.resource_id} className="flex flex-col gap-2">
              <ResourceCard rec={rec} />
              <button
                type="button"
                onClick={() => setSelected(rec.resource.resource_id)}
                className={`inline-flex items-center justify-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold ${
                  target === rec.resource.resource_id ? "bg-brand text-white" : "bg-surface-2 text-text-2 ring-1 ring-line hover:text-text"
                }`}
              >
                <Target className="size-3.5" aria-hidden /> Show skill gap
              </button>
            </div>
          ))}
        </div>
      </section>

      {target && (
        <section className="flex flex-col gap-4" aria-label="Skill gap" data-testid="skill-gap">
          {gap.isLoading && <CenterSpinner label="Computing skill gap" />}
          {gap.error && <ErrorAlert error={gap.error} />}
          {gap.data && (
            <>
              <header className="flex flex-col gap-3 rounded-3xl bg-surface-1 p-5 ring-1 ring-line sm:p-6">
                <h2 className="text-xl font-bold tracking-tight">
                  Skill gap for{" "}
                  <Link to={resourceHref(gap.data.career)} className="text-brand hover:underline">
                    {gap.data.title}
                  </Link>
                </h2>
                <div className="flex items-center gap-3">
                  <div className="h-2.5 flex-1 overflow-hidden rounded-full bg-surface-3">
                    <div className="h-full rounded-full bg-brand" style={{ width: `${Math.max(gap.data.coverage * 100, 1)}%` }} />
                  </div>
                  <span className="text-sm font-bold tabular">{Math.round(gap.data.coverage * 100)}% covered</span>
                </div>
                {gap.data.skills_rated ? (
                  <p className="text-xs text-text-3">{gap.data.basis}. Add skills in your profile to update this.</p>
                ) : (
                  <p className="rounded-xl border border-dashed border-line-strong px-3 py-2 text-xs text-text-2" data-testid="no-skill-ratings">
                    O*NET publishes no skill or knowledge ratings for this occupation yet, so the gap and the roadmap
                    cover its technologies only.
                  </p>
                )}
                <Link to={`/roadmap?career=${encodeURIComponent(gap.data.career)}`} className="self-start text-sm font-semibold text-brand hover:underline">
                  Turn this into a semester roadmap →
                </Link>
              </header>
              {gap.data.required.length === 0 ? (
                <Notice title="No requirements listed">O*NET lists no skills above the importance threshold for this occupation.</Notice>
              ) : (
                <ul className="flex flex-col gap-2">
                  {gap.data.required.map((g) => (
                    <GapRow key={`${g.kind}-${g.name}`} g={g} />
                  ))}
                </ul>
              )}
            </>
          )}
        </section>
      )}
    </div>
  );
}
