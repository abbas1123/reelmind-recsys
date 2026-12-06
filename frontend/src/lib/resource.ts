import { BookOpen, Briefcase, Building2, Cpu, FileText, GraduationCap, MonitorPlay, Sparkles, type LucideIcon } from "lucide-react";
import type { Resource, ResourceType } from "../api/types";

export const TYPE_META: Record<ResourceType, { label: string; plural: string; icon: LucideIcon; color: string }> = {
  university_course: { label: "University elective", plural: "University electives", icon: Building2, color: "#e0a526" },
  ocw_course: { label: "Academic course", plural: "Academic courses", icon: GraduationCap, color: "#7d8bff" },
  mooc_course: { label: "Online course", plural: "Online courses", icon: MonitorPlay, color: "#2fb59c" },
  book: { label: "Book", plural: "Books", icon: BookOpen, color: "#d9774a" },
  paper: { label: "Paper", plural: "Papers", icon: FileText, color: "#b07ae0" },
  career: { label: "Career path", plural: "Career paths", icon: Briefcase, color: "#e0567a" },
  technology: { label: "Technology", plural: "Technologies", icon: Cpu, color: "#3aa0d8" },
  skill: { label: "Skill", plural: "Skills", icon: Sparkles, color: "#8fb83a" },
};

export const ALL_TYPES = Object.keys(TYPE_META) as ResourceType[];

const LANG_NAMES: Record<string, string> = {
  en: "English", zh: "Chinese", az: "Azerbaijani", tr: "Turkish", ru: "Russian", de: "German", fr: "French",
  es: "Spanish", it: "Italian", ja: "Japanese", pt: "Portuguese", ko: "Korean", ar: "Arabic", nl: "Dutch",
};
export const langName = (code: string | null | undefined) => (code ? LANG_NAMES[code] ?? code : "unknown");

export function resourceHref(id: string) {
  return `/resource?id=${encodeURIComponent(id)}`;
}

export function popularityLabel(r: Pick<Resource, "popularity" | "popularity_kind">) {
  if (r.popularity === null || r.popularity === undefined || !r.popularity_kind) return null;
  return `${Math.round(r.popularity).toLocaleString()} ${r.popularity_kind}`;
}

export function careerTitle(value: string, careers: string[] | undefined) {
  const hit = careers?.find((c) => c.startsWith(`${value}|`));
  return hit ? hit.split("|", 2)[1] : value;
}

export const STATUS_LABEL = { accepted: "Interested", saved: "Saved", completed: "Completed", rejected: "Not for me" } as const;
