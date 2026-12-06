// Types mirror backend/app/schemas.py and the JSON reports in artifacts/reports/.

export type ResourceType =
  | "university_course"
  | "ocw_course"
  | "mooc_course"
  | "book"
  | "paper"
  | "career"
  | "technology"
  | "skill";

export type FeedbackStatus = "accepted" | "rejected" | "completed" | "saved";

export interface Health {
  status: "ok" | "degraded";
  engine_loaded: boolean;
  catalog_loaded: boolean;
  semantic_search: boolean;
  n_resources: number;
  detail: string | null;
}

export interface SkillLevel {
  name: string;
  level: number | null;
}

export interface Profile {
  university?: string | null;
  faculty?: string | null;
  department?: string | null;
  degree_program?: string | null;
  academic_year?: number | null;
  semester?: number | null;
  completed_courses?: string[];
  current_courses?: string[];
  academic_interests?: string[];
  interests?: string[];
  skills_have?: SkillLevel[];
  skills_want?: string[];
  career_goals?: string[];
  preferred_formats?: string[];
  languages?: string[];
  weekly_hours?: number | null;
  preferred_level?: string | null;
}

export interface User {
  id: number;
  display_name: string;
  onboarding_done: boolean;
  profile: Profile;
  created_at: string;
  n_feedback: number;
}

export interface Provenance {
  source: string;
  source_id: string;
  source_url: string | null;
  license: string | null;
  data_version: string | null;
  imported_at: string;
  transformations: string[];
}

export interface Resource {
  resource_id: string;
  resource_type: ResourceType;
  type_label: string;
  source: string;
  source_label: string;
  title: string;
  description: string;
  language: string | null;
  subjects: string[];
  departments: string[];
  level: string | null;
  formats: string[];
  authors: string[];
  year: number | null;
  url: string | null;
  license: string | null;
  popularity: number | null;
  popularity_kind: string | null;
  technologies: string[];
  extra: Record<string, unknown>;
  provenance?: Provenance | null;
  user_status: FeedbackStatus | null;
  user_rating: number | null;
}

export interface SkillMatch {
  have: string[];
  missing: string[];
  coverage: number;
}

export interface Recommendation {
  resource: Resource;
  score: number;
  reasons: string[];
  signals: Record<string, number>;
  skill_match: SkillMatch | null;
}

export interface DashboardSection {
  type: ResourceType;
  title: string;
  status: "ok" | "awaiting_official_data" | "unavailable";
  items: Recommendation[];
}

export interface Dashboard {
  user_id: number;
  sections: DashboardSection[];
}

export interface FeedbackRow {
  resource: Resource;
  status: FeedbackStatus | null;
  rating: number | null;
  updated_at: string;
}

export interface Options {
  departments: string[];
  resource_types: Record<string, number>;
  languages: Record<string, number>;
  formats: string[];
  levels: string[];
  interests: string[];
  technologies: string[];
  skills: string[];
  careers: string[]; // "resource_id|title"
}

export interface GapItem {
  name: string;
  kind: "skill" | "knowledge" | "technology" | string;
  importance: number | null;
  required_level: number | null;
  have: boolean;
  your_level: number | null;
  hot_technology?: boolean;
  in_demand?: boolean;
  resources?: Recommendation[];
}

export interface SkillGap {
  career: string;
  title: string;
  required: GapItem[];
  coverage: number;
  /** false when O*NET has technologies but no skill/knowledge ratings for the occupation */
  skills_rated: boolean;
  basis: string;
  career_resource: Resource;
}

export interface RoadmapEntry {
  resource_id: string;
  covers: string[];
  priority?: number;
  reasons: string[];
  after?: string[];
  resource: Resource;
}

export interface RoadmapSemester {
  semester: number;
  courses: RoadmapEntry[];
  reading: RoadmapEntry | null;
  skills: string[];
}

export interface Roadmap {
  career: string | null;
  career_resource?: Resource;
  basis: string;
  semesters: RoadmapSemester[];
  later: RoadmapEntry[];
  targets: GapItem[];
  uncovered_targets: string[];
  assumptions: {
    weekly_hours: number;
    hours_per_course_week: number;
    courses_per_semester: number;
    official_electives_available: boolean;
  };
  note: string;
}

export interface PrereqEdge {
  resource_id: string;
  support?: number;
  similarity?: number;
  reason: string;
  resource: Resource;
}

export interface Prerequisites {
  resource_id: string;
  from_graph: PrereqEdge[];
  from_text: PrereqEdge[];
  text: string | null;
}

export interface SearchResponse {
  mode: "keyword" | "semantic";
  results: Recommendation[];
}

export interface UniversityStatus {
  status: "awaiting_official_data" | "imported";
  file: string | null;
  imported_at?: string;
  accepted_rows: number;
  report?: Record<string, unknown>;
  columns: string[];
  required: string[];
}

// ---- evaluation report (artifacts/reports/model_comparison.json) ----
export type MetricMap = Record<string, number>;

export interface RankingResult {
  n_users: number;
  metrics: MetricMap;
  ci95?: Record<string, [number, number]>;
  beyond: MetricMap;
  [key: string]: unknown;
}

export interface ModelEntry {
  family: string;
  skipped?: string;
  best_params?: Record<string, unknown>;
  val?: RankingResult;
  val_cold?: Record<string, RankingResult>;
  test?: RankingResult;
  test_cold?: Record<string, RankingResult>;
  secondary_test?: RankingResult;
  fit_seconds_train_val?: number;
  note?: string;
}

export interface EvaluationReport {
  generated_at: string;
  quick_mode: boolean;
  dataset: Record<string, unknown> & { n_users: number; n_items: number; n_interactions: number };
  protocol: {
    primary_metric: string;
    relevance_threshold: number;
    feedback?: string;
    k_values: number[];
    bootstrap_samples: number;
    tasks: Record<string, number>;
  };
  models: Record<string, ModelEntry>;
  selection: { selected: string; rule: string; ranking: Array<Record<string, number | string>> };
  limitations: string[];
  seed: number;
  total_seconds: number;
}

export interface EdaSummary {
  n_users: number;
  n_items_catalog: number;
  n_items_rated: number;
  n_interactions: number;
  sparsity: number;
  item_popularity_gini: number;
  time_range: { min: string; max: string };
  interactions_per_user: { min: number; median: number; mean: number; max: number };
  charts?: string[];
  adapter_info?: { filtering_steps?: Record<string, number>; rules?: Record<string, unknown>; feedback?: string } & Record<string, unknown>;
  [key: string]: unknown;
}

export interface DatasetTypeStats {
  rows: number;
  missing: Record<string, number>;
  languages: Record<string, number>;
  departments: Record<string, number>;
}

export interface DatasetReport {
  generated_at: string;
  n_resources: number;
  by_type: Record<string, number>;
  type_labels: Record<string, string>;
  duplicates_dropped: number;
  sources: Record<
    string,
    { label: string; license?: string; limitations?: string; types: Record<string, DatasetTypeStats>; build?: Record<string, unknown> }
  >;
  derived: Record<string, number>;
  behaviour_subset: Record<string, unknown> | null;
  oulad: Record<string, unknown> | null;
  university_catalog: { status: string; accepted_rows: number };
  identity_policy: string;
}

export interface OuladMetrics {
  roc_auc: number;
  pr_auc?: number;
  brier?: number;
  accuracy?: number;
  precision?: number;
  recall?: number;
  f1?: number;
  threshold?: number;
  n?: number;
  positive_rate?: number;
  roc_auc_ci95?: [number, number];
}

export interface OuladReport {
  generated_at: string;
  question: string;
  dataset: Record<string, unknown> & {
    license: string;
    students_modelled: number;
    at_risk_share: number;
    split: { train: number; val: number; test: number; val_presentations: string[]; test_presentations: string[] };
    features: string[];
  };
  excluded_features: string[];
  selected: { model: string; params: Record<string, unknown>; rule: string; threshold_rule: string };
  test: OuladMetrics;
  models: Record<string, { test: Partial<OuladMetrics>; best_params?: Record<string, unknown> }>;
  permutation_importance_test: Array<{ feature: string; auc_drop: number }>;
  fairness_audit_test: Record<string, Array<Record<string, number | string>>>;
  insights: Record<string, Array<Record<string, number | string>>>;
  limitations: string;
}
