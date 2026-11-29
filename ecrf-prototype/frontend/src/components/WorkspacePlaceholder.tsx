import { SECTIONS, type WorkspaceSection } from "../workspace/sections";

export default function WorkspacePlaceholder({ section }: { section: WorkspaceSection }) {
  const definition = SECTIONS[section];
  return <div className="page">
    <div className="page-head"><h1 className="page-title">{definition.title}</h1><p className="muted small">{definition.description}</p></div>
    <section className="card workspace-placeholder" aria-label={`${definition.title} availability`}>
      <h2 className="section-title">Not connected yet</h2>
      <p className="muted small">This section is being prepared. No records or sample data are displayed.</p>
    </section>
  </div>;
}
