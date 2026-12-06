import type {
  Dashboard,
  DatasetReport,
  EdaSummary,
  EvaluationReport,
  FeedbackRow,
  FeedbackStatus,
  Health,
  OuladReport,
  Options,
  Prerequisites,
  Profile,
  Recommendation,
  Resource,
  ResourceType,
  Roadmap,
  SearchResponse,
  SkillGap,
  UniversityStatus,
  User,
} from "./types";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

type Query = Record<string, string | number | boolean | string[] | null | undefined>;

function qs(params?: Query): string {
  if (!params) return "";
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined || v === null || v === "") continue;
    if (Array.isArray(v)) v.forEach((x) => sp.append(k, x));
    else sp.append(k, String(v));
  }
  const s = sp.toString();
  return s ? `?${s}` : "";
}

async function parse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const data = await res.json();
      detail = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
    } catch {
      /* keep statusText */
    }
    throw new ApiError(res.status, detail);
  }
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T);
}

async function request<T>(method: string, path: string, body?: unknown, params?: Query): Promise<T> {
  const res = await fetch(`/api${path}${qs(params)}`, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  return parse<T>(res);
}

const get = <T>(path: string, params?: Query) => request<T>("GET", path, undefined, params);

export const api = {
  health: () => get<Health>("/health"),
  options: () => get<Options>("/meta/options"),

  users: () => get<User[]>("/users"),
  user: (id: number) => get<User>(`/users/${id}`),
  createUser: (display_name: string) => request<User>("POST", "/users", { display_name }),
  deleteUser: (id: number) => request<void>("DELETE", `/users/${id}`),
  saveProfile: (id: number, profile: Profile, complete = false) =>
    request<User>("PUT", `/users/${id}/profile`, profile, { complete }),

  dashboard: (id: number, k = 8) => get<Dashboard>(`/users/${id}/dashboard`, { k }),
  recommendations: (id: number, opts: { type?: ResourceType | null; k?: number; department?: string | null; language?: string | null } = {}) =>
    get<Recommendation[]>(`/users/${id}/recommendations`, opts),
  skillGap: (id: number, career: string) => get<SkillGap>(`/users/${id}/skill-gap`, { career }),
  roadmap: (id: number, opts: { career?: string | null; semesters?: number; weekly_hours?: number } = {}) =>
    get<Roadmap>(`/users/${id}/roadmap`, opts),

  setFeedback: (userId: number, resource_id: string, body: { status?: FeedbackStatus | null; rating?: number | null }) =>
    request<FeedbackRow>("PUT", `/users/${userId}/feedback`, { resource_id, ...body }),
  clearFeedback: (userId: number, resource_id: string) =>
    request<void>("DELETE", `/users/${userId}/feedback`, undefined, { resource_id }),
  feedback: (userId: number) => get<FeedbackRow[]>(`/users/${userId}/feedback`),
  logEvent: (userId: number, kind: "view" | "click" | "search" | "open_link", resource_id?: string, query?: string) =>
    request<void>("POST", `/users/${userId}/events`, { kind, resource_id, query }),

  browse: (opts: { type?: ResourceType | null; department?: string | null; language?: string | null; sort?: string; offset?: number; limit?: number } = {}) =>
    get<Resource[]>("/resources", opts),
  search: (q: string, opts: { mode?: "keyword" | "semantic"; type?: ResourceType | null; department?: string | null; language?: string | null; k?: number; user_id?: number | null } = {}) =>
    get<SearchResponse>("/search", { q, ...opts }),
  resource: (id: string, userId?: number | null) => get<Resource>("/resource", { id, user_id: userId ?? undefined }),
  similar: (id: string, k = 8, type?: ResourceType | null) => get<Recommendation[]>("/resource/similar", { id, k, type }),
  prerequisites: (id: string) => get<Prerequisites>("/resource/prerequisites", { id }),
  learningPaths: (id: string, userId?: number | null) =>
    get<{ resource_id: string; items: Recommendation[] }>("/resource/learning-paths", { id, user_id: userId ?? undefined }),

  evaluation: () => get<EvaluationReport>("/model/evaluation"),
  eda: () => get<EdaSummary>("/model/eda"),
  modelInfo: () => get<Record<string, unknown>>("/model/info"),
  oulad: () => get<OuladReport>("/analytics/oulad"),
  datasetReport: () => get<DatasetReport>("/datasets/report"),

  universityStatus: () => get<UniversityStatus>("/university/status"),
  importUniversity: async (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return parse<Record<string, unknown>>(await fetch("/api/university/import", { method: "POST", body: form }));
  },
};
