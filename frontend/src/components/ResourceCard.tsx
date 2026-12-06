import { Check, Bookmark, CircleCheckBig, ThumbsDown, Undo2 } from "lucide-react";
import { Link } from "react-router";
import type { FeedbackStatus, Recommendation, Resource } from "../api/types";
import { langName, popularityLabel, resourceHref, STATUS_LABEL, TYPE_META } from "../lib/resource";
import { useFeedback } from "../state/feedback";
import { RatingStars } from "./RatingStars";

export function TypeChip({ type }: { type: Resource["resource_type"] }) {
  const m = TYPE_META[type];
  const Icon = m.icon;
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-bold uppercase tracking-wider" style={{ background: `${m.color}22`, color: m.color }}>
      <Icon className="size-3.5" aria-hidden />
      {m.label}
    </span>
  );
}

const ACTIONS: { status: FeedbackStatus; label: string; icon: typeof Check }[] = [
  { status: "accepted", label: "Interested", icon: Check },
  { status: "saved", label: "Save", icon: Bookmark },
  { status: "completed", label: "Completed", icon: CircleCheckBig },
  { status: "rejected", label: "Not for me", icon: ThumbsDown },
];

export function FeedbackBar({ resource, compact = false }: { resource: Resource; compact?: boolean }) {
  const fb = useFeedback();
  if (!fb.enabled) return null;
  const busy = fb.set.isPending || fb.clear.isPending;
  const current = resource.user_status;
  return (
    <div className="flex flex-wrap items-center gap-1.5" data-testid="feedback-bar">
      {ACTIONS.map(({ status, label, icon: Icon }) => {
        const active = current === status;
        return (
          <button
            key={status}
            type="button"
            disabled={busy}
            aria-pressed={active}
            title={label}
            data-testid={`fb-${status}`}
            onClick={() =>
              active
                ? resource.user_rating
                  ? fb.set.mutate({ id: resource.resource_id, status: null, rating: resource.user_rating })
                  : fb.clear.mutate(resource.resource_id)
                : fb.set.mutate({ id: resource.resource_id, status, rating: resource.user_rating })
            }
            className={`inline-flex h-8 items-center gap-1.5 rounded-full px-3 text-xs font-semibold outline-none transition focus-visible:ring-2 focus-visible:ring-brand disabled:opacity-50 ${
              active
                ? status === "rejected"
                  ? "bg-[#ff5a6e]/20 text-[#ff8796]"
                  : "bg-white text-black"
                : "bg-surface-2 text-text-2 ring-1 ring-line hover:bg-surface-3 hover:text-text"
            }`}
          >
            <Icon className="size-3.5" aria-hidden />
            {!compact && label}
          </button>
        );
      })}
      <RatingStars
        size="sm"
        value={resource.user_rating}
        label={`Rate ${resource.title}`}
        onChange={(v) => fb.set.mutate({ id: resource.resource_id, status: current, rating: v })}
      />
      {(current || resource.user_rating) && (
        <button
          type="button"
          disabled={busy}
          onClick={() => fb.clear.mutate(resource.resource_id)}
          className="inline-flex h-8 items-center gap-1 rounded-full px-2 text-xs text-text-3 hover:text-text"
          title="Clear feedback"
        >
          <Undo2 className="size-3.5" aria-hidden />
          <span className="sr-only">Clear feedback</span>
        </button>
      )}
    </div>
  );
}

export function ResourceMeta({ r }: { r: Resource }) {
  const bits = [
    r.source_label,
    r.authors.length ? r.authors.slice(0, 2).join(", ") : null,
    r.year ? String(r.year) : null,
    r.level,
    r.language ? langName(r.language) : null,
    popularityLabel(r),
  ].filter(Boolean);
  return <p className="text-xs text-text-3">{bits.join(" · ")}</p>;
}

export function ResourceCard({ rec, showFeedback = true }: { rec: Recommendation; showFeedback?: boolean }) {
  const r = rec.resource;
  return (
    <article className="flex h-full flex-col gap-3 rounded-2xl bg-surface-1 p-4 ring-1 ring-line transition hover:ring-line-strong" data-testid="resource-card" data-type={r.resource_type}>
      <div className="flex items-start justify-between gap-2">
        <TypeChip type={r.resource_type} />
        {r.user_status && (
          <span className="rounded-full bg-surface-3 px-2 py-0.5 text-[11px] font-semibold text-text-2">{STATUS_LABEL[r.user_status]}</span>
        )}
      </div>
      <div className="flex flex-col gap-1">
        <Link to={resourceHref(r.resource_id)} className="line-clamp-2 text-[15px] font-bold leading-snug hover:underline" data-testid="resource-title">
          {r.title}
        </Link>
        <ResourceMeta r={r} />
      </div>
      {rec.reasons.length > 0 && (
        <ul className="flex flex-col gap-1" aria-label="Why recommended">
          {rec.reasons.slice(0, 3).map((x) => (
            <li key={x} className="flex gap-2 text-xs leading-relaxed text-text-2">
              <span className="mt-1.5 size-1.5 shrink-0 rounded-full bg-brand" aria-hidden />
              {x}
            </li>
          ))}
        </ul>
      )}
      {rec.skill_match && (
        <div className="flex flex-col gap-1.5">
          <div className="h-1.5 overflow-hidden rounded-full bg-surface-3" aria-label={`Skill coverage ${Math.round(rec.skill_match.coverage * 100)}%`}>
            <div className="h-full rounded-full bg-brand" style={{ width: `${Math.max(rec.skill_match.coverage * 100, 2)}%` }} />
          </div>
          <p className="text-xs text-text-3">
            You cover {Math.round(rec.skill_match.coverage * 100)}% of the top requirements
            {rec.skill_match.missing.length > 0 && <> · missing: {rec.skill_match.missing.slice(0, 3).join(", ")}</>}
          </p>
        </div>
      )}
      {showFeedback && (
        <div className="mt-auto pt-1">
          <FeedbackBar resource={r} compact />
        </div>
      )}
    </article>
  );
}

export function ResourceGrid({ items, showFeedback = true }: { items: Recommendation[]; showFeedback?: boolean }) {
  return (
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4">
      {items.map((rec) => (
        <ResourceCard key={rec.resource.resource_id} rec={rec} showFeedback={showFeedback} />
      ))}
    </div>
  );
}
