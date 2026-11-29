import { useEffect, useState, type ReactNode } from "react";
import { Link, NavLink, useLocation } from "react-router-dom";
import { api } from "../api/client";
import type { Health } from "../api/types";
import { useAuth } from "../auth/useAuth";
import Icon, { type IconName } from "./Icon";
import { workspaceTitle } from "../workspace/sections";
import { ROLE_LABEL } from "../format";
import "../styles/navigation-theme.css";
import "../styles/workspace-navigation.css";

const ID_IN_PATH = /^\/(?:sponsor\/p|site\/s|listing)\/(\d+)/;
const WORKSPACE_LINKS: { path: string; label: string; icon: IconName }[] = [
  { path: "upload", label: "Upload Protocol", icon: "upload" },
  { path: "ecrfs", label: "eCRF Management", icon: "forms" },
  { path: "ecrf-status", label: "eCRF Status", icon: "progress" },
  { path: "data", label: "Clinical Data Review", icon: "data" },
  { path: "reports", label: "Analytics & Reports", icon: "reports" },
  { path: "queries", label: "Queries", icon: "queries" },
];
const PROTOCOL_LINKS: { path: string; label: string; icon: IconName }[] = [
  { path: "visits", label: "Visits & extraction", icon: "visits" },
  { path: "review", label: "Review eCRF", icon: "forms" },
  { path: "checks", label: "Edit checks", icon: "progress" },
  { path: "sites", label: "Hospitals", icon: "sites" },
  { path: "data", label: "Data review", icon: "data" },
  { path: "dashboard", label: "Protocol reports", icon: "reports" },
];

export default function Layout({ children }: { children: ReactNode }) {
  const { pathname } = useLocation();
  const { me, signOut, can } = useAuth();
  const [health, setHealth] = useState<Health | null>(null);
  const [healthError, setHealthError] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [openItems, setOpenItems] = useState(0);
  const hasInbox = !can("users.manage");
  // The badge is the alert: queries where it is this user's turn, either
  // to answer the other side or to close one they raised that has been
  // answered. The server works that out per row. Refreshed on navigation.
  const hasQueries = can("query.raise") || can("query.answer") || can("query.close");
  useEffect(() => {
    if (!me || !hasQueries) return;
    api.queries().then((q) => setOpenItems(q.filter((x) => x.for_me).length)).catch(() => setOpenItems(0));
  }, [me, pathname, hasQueries]);

  const [unread, setUnread] = useState(0);
  useEffect(() => {
    if (!me || me.must_change_password || !hasInbox) return;
    const refresh = () => { api.unreadNotifications().then((r) => setUnread(r.unread)).catch(() => setUnread(0)); };
    refresh();
    window.addEventListener("notifications-changed", refresh);
    return () => window.removeEventListener("notifications-changed", refresh);
  }, [me, pathname, hasInbox]);


  useEffect(() => {
    let active = true;
    api.health().then((value) => { if (active) setHealth(value); }).catch(() => { if (active) setHealthError(true); });
    return () => { active = false; };
  }, []);
  const id = pathname.match(ID_IN_PATH)?.[1];
  const sponsor = me?.org.type === "sponsor";
  const section = pathname.split("/")[2] ?? "dashboard";
  const title = pathname.startsWith("/listing/") ? "Data listing" : ({ "/admin": "Administration", "/glossary": "Glossary", "/notifications": "Notifications", "/listing": "Data listing" } as Record<string, string>)[pathname] ?? (id ? (PROTOCOL_LINKS.find((item) => pathname.endsWith(`/${item.path}`))?.label ?? "Patients") : sponsor ? workspaceTitle(section) ?? "All protocols" : section === "queries" ? "Queries" : "Studies");
  const initials = me?.user.name.split(/\s+/).map((word) => word[0]).slice(0, 2).join("") ?? "";
  const pillState = health ? "" : healthError ? " offline" : " pending";

  return <div className="shell workspace-shell">
    <aside className="sidebar" aria-label="Workspace sidebar">
      <div className="brand workspace-brand">
        <Link to={can("users.manage") ? "/admin" : sponsor ? "/sponsor" : "/site"} className="brand-logo"><img src="/logo.png" alt="Phoenix Clinical Research" /></Link>
        {hasInbox && <Link className="sidebar-bell" to={sponsor ? "/sponsor/notifications" : "/notifications"} aria-label={unread ? `Notifications, ${unread} unread` : "Notifications"}><Icon name="bell" />{unread > 0 && <span className="nav-badge">{unread}</span>}</Link>}
        <button type="button" className="sidebar-toggle" aria-controls="workspace-navigation" aria-expanded={mobileOpen} onClick={() => setMobileOpen(!mobileOpen)}><Icon name={mobileOpen ? "close" : "menu"} /><span>{mobileOpen ? "Close menu" : "Menu"}</span></button>
      </div>
      <nav id="workspace-navigation" className={`nav workspace-nav${mobileOpen ? " is-open" : ""}`} aria-label="Main" onClick={(event) => { if ((event.target as Element).closest("a")) setMobileOpen(false); }}>
        <p className="workspace-nav-label">Workspace</p>
        {can("users.manage") && <NavLink to="/admin"><Icon name="patients" /><span>Administration</span></NavLink>}
        {sponsor ? <>
          <NavLink to="/sponsor" end><Icon name="dashboard" /><span>Dashboard</span></NavLink>
          <details className="workspace-studies" open>
            <summary><Icon name="protocols" /><span>Studies</span><Icon name="chevron" className="workspace-disclosure" /></summary>
            <div className="workspace-study-links"><NavLink to="/sponsor/studies"><Icon name="protocols" /><span>All studies</span></NavLink><NavLink to="/sponsor/protocols"><Icon name="forms" /><span>All protocols</span></NavLink></div>
          </details>
          {WORKSPACE_LINKS.map((item) => <NavLink key={item.path} to={`/sponsor/${item.path}`}><Icon name={item.icon} /><span>{item.label}</span>{item.path === "queries" && openItems > 0 && <span className="nav-badge">{openItems}</span>}</NavLink>)}
          {id && <div className="nav-group nav-protocol-tools"><p className="nav-group-label">Protocol {id}</p>{PROTOCOL_LINKS.filter((item) => item.path === "visits" ? can("protocol.extract") : item.path === "checks" ? can("form.edit") || can("protocol.lock") : item.path === "sites" ? can("sites.assign") : item.path === "data" ? can("listing.view") : item.path === "dashboard" ? can("dashboard.view") : true).map((item) => <NavLink key={item.path} to={`/sponsor/p/${id}/${item.path}`}><Icon name={item.icon} /><span>{item.label}</span></NavLink>)}{can("listing.view") && <NavLink to={`/listing/${id}`}><Icon name="data" /><span>Data listing</span></NavLink>}</div>}
        </> : <>
          <NavLink to="/site" end><Icon name="protocols" /><span>Studies</span></NavLink>
          {hasQueries && <NavLink to="/site/queries"><Icon name="queries" /><span>Queries</span>{openItems > 0 && <span className="nav-badge">{openItems}</span>}</NavLink>}
          <NavLink to="/notifications"><Icon name="bell" /><span>Notifications</span></NavLink>
          {id && <div className="nav-group"><p className="nav-group-label">Study {id}</p><NavLink to={`/site/s/${id}/patients`}><Icon name="patients" /><span>Patients</span></NavLink>{can("listing.view") && <NavLink to={`/listing/${id}`}><Icon name="data" /><span>Data listing</span></NavLink>}{can("dashboard.view") && <NavLink to={`/site/s/${id}/dashboard`}><Icon name="reports" /><span>Dashboard</span></NavLink>}</div>}
        </>}
      </nav>
      {me && <div className="identity workspace-identity">
        <span className="workspace-avatar" aria-hidden="true">{initials}</span>
        <details className="workspace-account"><summary aria-label="Account menu"><span className="identity-org">{me.user.name}</span><span className="identity-user" title={`${ROLE_LABEL[me.role]} · ${me.org.name}`}>{ROLE_LABEL[me.role]} · {me.org.name}</span></summary><div className="workspace-account-links"><Link to="/change-password">Change password</Link><Link to="/glossary">Glossary</Link></div></details>
        <button type="button" className="identity-out" onClick={signOut} aria-label="Sign out" title="Sign out"><Icon name="signOut" /></button>
      </div>}
      <div className="sidebar-foot"><span className={`backend-pill${pillState}`} title="Extraction backend">{health ? `${health.backend} · ${health.model}` : healthError ? "backend offline" : "connecting…"}</span></div>
    </aside>
    <main>
      {pathname !== "/sponsor" && <header className="workspace-navigation-header"><nav aria-label="Breadcrumb"><Link to={sponsor ? "/sponsor" : "/site"}>Workspace</Link><Icon name="chevron" /><span aria-current="page">{id ? `Protocol ${id} · ${title}` : title}</span></nav></header>}
      {children}
    </main>
  </div>;
}
