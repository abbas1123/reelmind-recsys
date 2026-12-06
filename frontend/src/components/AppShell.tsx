import { useQuery } from "@tanstack/react-query";
import { BarChart3, Briefcase, Building2, Compass, LayoutDashboard, Map, Search, UserRound, type LucideIcon } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { NavLink, useLocation, useNavigate } from "react-router";
import { api } from "../api/client";
import { useProfile } from "../state/profile";

const NAV: { to: string; label: string; icon: LucideIcon; needsProfile: boolean; mobile: boolean }[] = [
  { to: "/home", label: "Dashboard", icon: LayoutDashboard, needsProfile: true, mobile: true },
  { to: "/explore", label: "Explore", icon: Compass, needsProfile: false, mobile: true },
  { to: "/careers", label: "Careers", icon: Briefcase, needsProfile: true, mobile: true },
  { to: "/roadmap", label: "Roadmap", icon: Map, needsProfile: true, mobile: true },
  { to: "/me", label: "My learning", icon: UserRound, needsProfile: true, mobile: true },
  { to: "/insights", label: "Insights", icon: BarChart3, needsProfile: false, mobile: false },
  { to: "/university", label: "University catalogue", icon: Building2, needsProfile: false, mobile: false },
];

export function initials(name: string) {
  return name
    .split(/\s+/)
    .map((p) => p[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();
}

export function avatarGradient(id: number) {
  const hues = [230, 175, 265, 200, 145, 300, 30];
  const h = hues[id % hues.length];
  return `linear-gradient(135deg, hsl(${h} 70% 55%), hsl(${(h + 40) % 360} 65% 40%))`;
}

function Logo() {
  return (
    <span className="flex items-center gap-2.5">
      <img src="/favicon.svg" alt="" className="size-8" />
      <span className="flex flex-col leading-tight">
        <span className="text-[15px] font-extrabold tracking-tight">Academic &amp; Career</span>
        <span className="text-[11px] font-semibold uppercase tracking-wider text-text-3">Recommender</span>
      </span>
    </span>
  );
}

function ProfileButton() {
  const { profile } = useProfile();
  const navigate = useNavigate();
  return (
    <button
      type="button"
      onClick={() => navigate("/")}
      className="flex items-center gap-2.5 rounded-full p-1 pr-3 text-left outline-none ring-1 ring-line transition hover:bg-white/5 focus-visible:ring-2 focus-visible:ring-brand"
    >
      <span className="sr-only">Switch profile, </span>
      <span
        className="grid size-8 place-items-center rounded-full text-xs font-bold text-white"
        style={{ background: profile ? avatarGradient(profile.id) : "var(--surface-3)" }}
        aria-hidden
      >
        {profile ? initials(profile.display_name) : "?"}
      </span>
      <span className="max-w-36 truncate text-sm font-semibold" data-testid="current-profile">
        {profile?.display_name ?? "Choose profile"}
      </span>
    </button>
  );
}

function TopSearch() {
  const navigate = useNavigate();
  const location = useLocation();
  const [q, setQ] = useState("");
  useEffect(() => setQ(""), [location.pathname]);
  if (location.pathname === "/explore") return <div className="flex-1" />;
  return (
    <form
      role="search"
      className="relative hidden max-w-md flex-1 md:block"
      onSubmit={(e) => {
        e.preventDefault();
        navigate(q.trim() ? `/explore?q=${encodeURIComponent(q.trim())}` : "/explore");
      }}
    >
      <Search className="pointer-events-none absolute left-4 top-1/2 size-4 -translate-y-1/2 text-text-3" aria-hidden />
      <input
        value={q}
        onChange={(e) => setQ(e.target.value)}
        placeholder="Search courses, books, papers, careers…"
        aria-label="Quick search"
        className="h-11 w-full rounded-full bg-surface-2 pl-11 pr-4 text-sm text-text outline-none ring-1 ring-line placeholder:text-text-3 focus:ring-2 focus:ring-brand"
      />
    </form>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const { profileId } = useProfile();
  // Poll until the models are up (e.g. the page was opened while the backend was still starting).
  const health = useQuery({
    queryKey: ["health"],
    queryFn: api.health,
    refetchInterval: (q) => (q.state.data?.status === "ok" ? false : 5000),
  });
  const nav = NAV.filter((n) => !n.needsProfile || profileId);
  const mobileNav = nav.filter((n) => n.mobile || !profileId);

  return (
    <div className="min-h-dvh bg-bg">
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-[256px] flex-col gap-6 border-r border-line bg-bg-elev px-4 py-6 lg:flex">
        <NavLink to={profileId ? "/home" : "/"} className="px-2" aria-label="Home">
          <Logo />
        </NavLink>
        <nav aria-label="Main" className="flex flex-col gap-1">
          {nav.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-semibold transition ${
                  isActive ? "bg-white/10 text-text" : "text-text-3 hover:bg-white/5 hover:text-text"
                }`
              }
            >
              <Icon className="size-5" aria-hidden />
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="mt-auto rounded-2xl bg-surface-1 p-4 ring-1 ring-line">
          <p className="flex items-center gap-2 text-xs font-semibold text-text-2" data-testid="health">
            <span
              className={`size-2 rounded-full ${!health.data ? "bg-surface-3" : health.data.status === "ok" ? "bg-[#3ddc97]" : "bg-[#f7c548]"}`}
              aria-hidden
            />
            {!health.data
              ? health.isError
                ? "Backend not reachable"
                : "Checking models…"
              : health.data.status === "ok"
                ? `${health.data.n_resources.toLocaleString()} resources · on-device`
                : "Models not loaded"}
          </p>
          <p className="mt-1.5 text-xs leading-relaxed text-text-3">
            Computed on this machine from MOOCCubeX, MIT OCW, Open Library, OpenAlex, O*NET and OULAD. No cloud APIs.
          </p>
        </div>
      </aside>

      <div className="lg:pl-[256px]">
        <header className="sticky top-0 z-30 bg-bg/80 backdrop-blur-xl">
          <div className="flex h-16 items-center gap-4 px-4 sm:px-6 lg:px-10">
            <NavLink to={profileId ? "/home" : "/"} className="lg:hidden" aria-label="Home">
              <Logo />
            </NavLink>
            <TopSearch />
            <div className="ml-auto">
              <ProfileButton />
            </div>
          </div>
        </header>
        <main className="px-4 pb-28 pt-4 sm:px-6 lg:px-10 lg:pb-16">{children}</main>
        <footer className="hidden px-10 pb-10 text-xs leading-relaxed text-text-3 lg:block">
          Data: MOOCCubeX (THU-KEG, XuetangX) · MIT OpenCourseWare (CC BY-NC-SA 4.0) · Open Library (CC0) · OpenAlex (CC0) ·
          O*NET 31.0 by USDOL/ETA (CC BY 4.0) · OULAD (CC BY 4.0). MIT OCW and MOOCCubeX courses are external learning
          materials, not electives of your university. Recommendations are suggestions; discuss study plans with your advisor.
        </footer>
      </div>

      <nav
        aria-label="Mobile"
        className="fixed inset-x-0 bottom-0 z-40 grid border-t border-line bg-bg/90 pb-[env(safe-area-inset-bottom)] backdrop-blur-xl lg:hidden"
        style={{ gridTemplateColumns: `repeat(${mobileNav.length}, minmax(0, 1fr))` }}
      >
        {mobileNav.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) => `flex flex-col items-center gap-1 py-2.5 text-[11px] font-semibold ${isActive ? "text-text" : "text-text-3"}`}
          >
            <Icon className="size-5" aria-hidden />
            {label.split(" ")[0]}
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
