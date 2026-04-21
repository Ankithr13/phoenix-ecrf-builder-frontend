'use client';

import { useRouter } from 'next/navigation';
import { mockStudies } from '@/app/utils/store';
import { CheckCircle2, FileText, ClipboardList } from 'lucide-react';
import '@/app/site/tasks/SiteTasks.css'; // Will copy this soon
import { formatDistanceToNow, addDays } from 'date-fns';

export default function SponsorTasks() {
  const router = useRouter();
  const study = mockStudies[0]; // PX-2026-Alpha

  const tasks = [
    {
      id: 'st1',
      title: 'Review Feasibility: Dr. Sarah Jenkins',
      siteId: 's1',
      type: 'feasibility',
      status: 'pending',
      due: new Date(),
      icon: ClipboardList,
    },
    {
      id: 'st2',
      title: 'Countersign CDA: Mayo Clinic',
      siteId: 's2',
      type: 'document',
      status: 'pending',
      due: addDays(new Date(), 1),
      icon: FileText,
    },
    {
      id: 'st3',
      title: 'Review Draft Budget: Mass General',
      siteId: 's7',
      type: 'document',
      status: 'pending',
      due: addDays(new Date(), 3),
      icon: FileText,
    },
    {
      id: 'st4',
      title: 'Review Feasibility: Dr. Elena Rostova',
      siteId: 's3',
      type: 'feasibility',
      status: 'completed',
      due: new Date(),
      icon: CheckCircle2,
    },
  ];

  return (
    <div className="page-container animate-fade-in">
      <header className="page-header">
        <div className="header-breadcrumbs mono">Dashboard / My Tasks</div>
        <h1>My Tasks</h1>
        <p className="mono meta">Action items across all assigned active studies</p>
      </header>

      <div className="tasks-layout">
        <section className="tasks-main">
          <div className="task-section-header">
            <h3>Pending Actions</h3>
            <span className="task-count mono">3 Remaining</span>
          </div>

          <div className="task-list">
            {tasks
              .filter((t) => t.status === 'pending')
              .map((task) => (
                <div
                  key={task.id}
                  className="task-item actionable"
                  onClick={() => router.push(`/sponsor/studies/${study.id}/site/${task.siteId}`)}
                >
                  <div className="task-icon pending">
                    <task.icon size={20} />
                  </div>
                  <div className="task-content">
                    <h4 className="task-title">{task.title}</h4>
                    <div className="task-meta mono">Due in {formatDistanceToNow(task.due)}</div>
                  </div>
                  <button className="btn-outline">Go to task</button>
                </div>
              ))}
          </div>

          <div className="task-section-header mt-48">
            <h3>Completed</h3>
          </div>

          <div className="task-list">
            {tasks
              .filter((t) => t.status === 'completed')
              .map((task) => (
                <div
                  key={task.id}
                  className="task-item completed"
                  onClick={() => router.push(`/sponsor/studies/${study.id}/site/${task.siteId}`)}
                >
                  <div className="task-icon complete">
                    <CheckCircle2 size={20} />
                  </div>
                  <div className="task-content">
                    <h4 className="task-title">{task.title}</h4>
                    <div className="task-meta mono">Completed</div>
                  </div>
                </div>
              ))}
          </div>
        </section>

        <aside className="tasks-sidebar">
          <div className="info-card">
            <h4 className="mono">Active Studies</h4>
            <div className="study-summary">
              <strong>{study.protocolId}</strong>
              <span>{study.name}</span>
            </div>
            <button className="btn-full mt-16" onClick={() => router.push(`/sponsor/studies/${study.id}`)}>
              Open Study Dashboard
            </button>
          </div>
        </aside>
      </div>
    </div>
  );
}
