import { Navigate, Outlet, Route, Routes, useLocation, useParams } from "react-router-dom";
import AuthProvider from "./auth/AuthProvider";
import { useAuth } from "./auth/useAuth";
import type { OrgType } from "./api/types";
import Layout from "./components/Layout";
import Admin from "./pages/Admin";
import ChangePassword from "./pages/ChangePassword";
import Checks from "./pages/Checks";
import Dashboard from "./pages/Dashboard";
import DataEntry from "./pages/DataEntry";
import DataReview from "./pages/DataReview";
import Glossary from "./pages/Glossary";
import Listing from "./pages/Listing";
import Login from "./pages/Login";
import Notifications from "./pages/Notifications";
import Patients from "./pages/Patients";
import Queries from "./pages/Queries";
import Review from "./pages/Review";
import Sites from "./pages/Sites";
import Studies from "./pages/Studies";
import Visits from "./pages/Visits";
import WorkspaceDashboard from "./pages/WorkspaceDashboard";
import WorkspacePlaceholder from "./components/WorkspacePlaceholder";
import StudyWorkspace from "./pages/StudyWorkspace";
import ProtocolUpload from "./pages/ProtocolUpload";
import ProtocolWorkspace from "./pages/ProtocolWorkspace";
import EcrfStatus from "./pages/EcrfStatus";
import ClinicalDataReview from "./pages/ClinicalDataReview";

const HOME: Record<OrgType, string> = { sponsor: "/sponsor", site: "/site" };

/* Everything below /login needs a session. While /me is still loading we
   render nothing rather than flash the login page at a signed-in user. */
function RequireAuth() {
  const { me, loading } = useAuth();
  const { pathname, search } = useLocation();
  if (loading) return null;
  if (!me) return <Navigate to={`/login?next=${encodeURIComponent(pathname + search)}`} replace />;
  // A temporary password reaches nothing else until it is changed.
  if (me.must_change_password) return <Navigate to="/change-password" replace />;
  return <Outlet />;
}

/* Each portal belongs to one side: the sponsor roles or the site roles. Which
   items a person sees inside it comes from their permissions, in Layout.
   Opening the other portal sends you to your own home instead of showing an
   empty page. */
function Portal({ type }: { type: OrgType }) {
  const { me } = useAuth();
  if (me && me.org.type !== type) return <Navigate to={HOME[me.org.type]} replace />;
  return <Layout><Outlet /></Layout>;
}

function Home() {
  const { me } = useAuth();
  if (me?.role === "admin") return <Navigate to="/admin" replace />;
  return <Navigate to={me ? HOME[me.org.type] : "/login"} replace />;
}

/* Old bookmarks from before the portals existed. */
function Legacy({ to }: { to: (id: string) => string }) {
  const { id = "" } = useParams();
  return <Navigate to={to(id)} replace />;
}

export default function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/change-password" element={<ChangePassword />} />
        <Route element={<RequireAuth />}>
          <Route path="/" element={<Home />} />
          <Route path="/glossary" element={<Layout><Glossary /></Layout>} />
          <Route path="/admin" element={<Layout><Admin /></Layout>} />
          <Route path="/notifications" element={<Layout><Notifications /></Layout>} />
          <Route path="/listing/:id/:form?" element={<Layout><Listing /></Layout>} />

          <Route element={<Portal type="sponsor" />}>
            <Route path="/sponsor" element={<WorkspaceDashboard />} />
            <Route path="/sponsor/protocols" element={<ProtocolWorkspace />} />
            <Route path="/sponsor/studies" element={<StudyWorkspace />} />
            <Route path="/sponsor/upload" element={<ProtocolUpload />} />
            <Route path="/sponsor/ecrfs" element={<ProtocolWorkspace destination="review" />} />
            <Route path="/sponsor/ecrf-status" element={<EcrfStatus />} />
            <Route path="/sponsor/data" element={<ClinicalDataReview />} />
            <Route path="/sponsor/reports" element={<WorkspacePlaceholder section="reports" />} />
            <Route path="/sponsor/notifications" element={<Notifications />} />
            <Route path="/sponsor/queries" element={<Queries />} />
            <Route path="/sponsor/p/:id/visits" element={<Visits />} />
            <Route path="/sponsor/p/:id/review" element={<Review />} />
            <Route path="/sponsor/p/:id/checks" element={<Checks />} />
            <Route path="/sponsor/p/:id/sites" element={<Sites />} />
            <Route path="/sponsor/p/:id/data" element={<DataReview />} />
            <Route path="/sponsor/p/:id/dashboard" element={<Dashboard />} />
          </Route>

          <Route element={<Portal type="site" />}>
            <Route path="/site" element={<Studies />} />
            <Route path="/site/queries" element={<Queries />} />
            <Route path="/site/s/:id/patients" element={<Patients />} />
            <Route path="/site/s/:id/patients/:subject" element={<DataEntry />} />
            <Route path="/site/s/:id/dashboard" element={<Dashboard />} />
          </Route>

          {/* Study notifications are now a filter on the one Notifications page. */}
          <Route path="/sponsor/p/:id/notifications" element={<Legacy to={(id) => `/notifications?protocol=${id}`} />} />
          <Route path="/site/s/:id/notifications" element={<Legacy to={(id) => `/notifications?protocol=${id}`} />} />
          <Route path="/review/:id" element={<Legacy to={(id) => `/sponsor/p/${id}/review`} />} />
          <Route path="/dashboard/:id" element={<Legacy to={(id) => `/sponsor/p/${id}/dashboard`} />} />
          <Route path="/data/:id" element={<Legacy to={(id) => `/site/s/${id}/patients`} />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </AuthProvider>
  );
}
