'use client';

import { Suspense } from 'react';
import { useState } from 'react';
import { useSearchParams } from 'next/navigation';
import { mockDoctors, mockStudies } from '@/app/utils/store';
import { Search, MapPin, Building2, Stethoscope, Mail } from 'lucide-react';
import './SiteDiscovery.css';

function SiteDiscoveryContent() {
  const [searchTerm, setSearchTerm] = useState('');
  const searchParams = useSearchParams();
  const studyId = searchParams.get('studyId');
  const study = studyId ? mockStudies.find((s) => s.id === studyId) : null;

  const filteredDoctors = mockDoctors.filter(
    (doc) =>
      doc.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      doc.specialty.toLowerCase().includes(searchTerm.toLowerCase()) ||
      doc.hospital.toLowerCase().includes(searchTerm.toLowerCase()) ||
      doc.location.toLowerCase().includes(searchTerm.toLowerCase())
  );

  return (
    <div className="page-container animate-fade-in">
      {study && (
        <div className="context-banner mono">
          Currently Recruiting For:{' '}
          <strong>
            {study.protocolId} - {study.name}
          </strong>
        </div>
      )}
      <header className="page-header mt-16">
        <h1>Site &amp; Investigator Discovery</h1>
        <p className="mono meta">
          {study
            ? `Find and invite investigators to ${study.protocolId}.`
            : 'Search the network, view procedure pricing, and invite to study.'}
        </p>
      </header>

      <div className="discovery-search-bar">
        <Search size={20} className="search-icon" />
        <input
          type="text"
          placeholder="Search by name, hospital, specialty, or location..."
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
          className="search-input"
        />
      </div>

      <div className="discovery-results">
        <p className="mono meta results-count">{filteredDoctors.length} Investigators Found</p>

        <div className="doctor-cards-grid">
          {filteredDoctors.map((doc) => (
            <div key={doc.id} className="doctor-card">
              <div className="doctor-card-header">
                <div>
                  <h3 className="doctor-name">{doc.name}</h3>
                  <div className="doctor-meta">
                    <span className="mono">
                      <Stethoscope size={14} /> {doc.specialty}
                    </span>
                    <span className="mono">
                      <Building2 size={14} /> {doc.hospital}
                    </span>
                    <span className="mono">
                      <MapPin size={14} /> {doc.location}
                    </span>
                  </div>
                </div>
                <div className="patient-volume">
                  <span className="volume-number">{doc.patientVolume}</span>
                  <span className="mono volume-label">Est. Monthly Patients</span>
                </div>
              </div>

              <div className="pricing-section">
                <h4 className="mono subsection-title">Standard Procedure Rates</h4>
                <div className="pricing-list">
                  {doc.pricing.map((price, idx) => (
                    <div key={idx} className="pricing-item">
                      <span className="procedure-name">{price.procedure}</span>
                      <span className="mono procedure-cost">${price.cost.toLocaleString()}</span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="doctor-card-footer">
                {doc.feasibilitySent ? (
                  <button className="btn-full disabled" disabled>
                    <Mail size={16} /> Feasibility Sent ({doc.feasibilityStatus})
                  </button>
                ) : (
                  <button className="btn-full action">
                    <Mail size={16} /> {study ? `Send ${study.protocolId} Form` : 'Send Feasibility Invite'}
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export default function SiteDiscovery() {
  return (
    <Suspense fallback={<div>Loading...</div>}>
      <SiteDiscoveryContent />
    </Suspense>
  );
}
