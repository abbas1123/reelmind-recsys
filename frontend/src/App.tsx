import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router";
import { AppShell } from "./components/AppShell";
import { CenterSpinner } from "./components/Feedback";
import CareersPage from "./pages/CareersPage";
import DashboardPage from "./pages/DashboardPage";
import ExplorePage from "./pages/ExplorePage";
import MePage from "./pages/MePage";
import OnboardingPage from "./pages/OnboardingPage";
import ProfilesPage from "./pages/ProfilesPage";
import ResourcePage from "./pages/ResourcePage";
import RoadmapPage from "./pages/RoadmapPage";
import UniversityPage from "./pages/UniversityPage";
import { useProfile } from "./state/profile";

// Recharts is only needed on the insights page: keep it out of the main bundle.
const InsightsPage = lazy(() => import("./pages/InsightsPage"));

function RequireProfile({ children }: { children: React.ReactNode }) {
  const { profileId } = useProfile();
  return profileId === null ? <Navigate to="/" replace /> : <>{children}</>;
}

export default function App() {
  return (
    <AppShell>
      <Routes>
        <Route path="/" element={<ProfilesPage />} />
        <Route path="/onboarding" element={<RequireProfile><OnboardingPage /></RequireProfile>} />
        <Route path="/home" element={<RequireProfile><DashboardPage /></RequireProfile>} />
        <Route path="/careers" element={<RequireProfile><CareersPage /></RequireProfile>} />
        <Route path="/roadmap" element={<RequireProfile><RoadmapPage /></RequireProfile>} />
        <Route path="/me" element={<RequireProfile><MePage /></RequireProfile>} />
        <Route path="/explore" element={<ExplorePage />} />
        <Route path="/resource" element={<ResourcePage />} />
        <Route path="/university" element={<UniversityPage />} />
        <Route
          path="/insights"
          element={
            <Suspense fallback={<CenterSpinner label="Loading insights" />}>
              <InsightsPage />
            </Suspense>
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppShell>
  );
}
