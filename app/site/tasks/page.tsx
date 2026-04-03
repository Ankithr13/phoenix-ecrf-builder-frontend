'use client';

import { useRouter } from 'next/navigation';
import { mockStudies } from '@/app/utils/store';
import { CheckCircle2, Clock, FileText, ClipboardList } from 'lucide-react';
import './SiteTasks.css';
import { formatDistanceToNow, addDays } from 'date-fns';

export default function SiteTasks() {
  const router = useRouter();
  // Assume we log in as the PI for Memorial Sloan Kettering
  const mySiteId = 's1';
  const study = mockStudies[0]; // PX-2026-Alpha

  const tasks = [
    {
      id: 't1',
      title: 'Complete Site Feasibility Questionnaire',
      type: 'feasibility',
      status: 'completed',
      due: new Date(),
      icon: ClipboardList,
    },
    { id: 't2', title: 'Upload Signed CDA', type: 'document', status: 'completed', due: new Date(), icon: FileText },
    {
      id: 't3',
      title: 'Upload Principal Investigator CV',
      type: 'document',
      status: 'completed',
      due: new Date(),
      icon: FileText,
    },
    {
      id: 't4',
      title: 'Submit Draft Budget for Review',
      type: 'document',
      status: 'pending',
      due: addDays(new Date(), 2),
      icon: FileText,
    },
    {
      id: 't5',
      title: 'Schedule Site Initiation Visit (SIV)',
      type: 'milestone',
      status: 'pending',
      due: addDays(new Date(), 14),
      icon: Clock,
    },
  ];

  return (
    <div className="page-container animate-fade-in">
      <header className="page-header">
        <div className="header-breadcrumbs mono">Dashboard / My Tasks</div>
        <h1>My Tasks</h1>
        <p className="mono meta">Action items for Memorial Sloan Kettering</p>
      </header>

      <div className="tasks-layout">
        <section className="tasks-main">
          <div className="task-section-header">
            <h3>Pending Actions</h3>
            <span className="task-count mono">2 Remaining</span>
          </div>

          <div className="task-list">
            {tasks
              .filter((t) => t.status === 'pending')
              .map((task) => (
                <div
                  key={task.id}
                  className="task-item actionable"
                  onClick={() => router.push(`/site/study/${study.id}/site/${mySiteId}`)}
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
                  onClick={() => router.push(`/site/study/${study.id}/site/${mySiteId}`)}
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
            <button className="btn-full mt-16" onClick={() => router.push(`/site/study/${study.id}/site/${mySiteId}`)}>
              Open Study Workspace
            </button>
          </div>
        </aside>
      </div>
    </div>
  );
}
