// store.ts - Mock data for the prototype
import { subDays } from 'date-fns';

export type StatusType = 'Invited' | 'Active' | 'Blocked' | 'Ready';

export interface ISite {
  id: string;
  name: string;
  piName: string;
  status: StatusType;
  blockerReason?: string;
  nextAction: string;
  lastActivityAt: Date;
  feasibilityComplete: boolean;
  documentsCompleted: number;
  documentsTotal: number;
}

export interface IStudy {
  id: string;
  protocolId: string;
  name: string;
  phase: string;
  indication: string;
  sites: ISite[];
}

// New interfaces for Site Discovery
export interface IProcedurePricing {
  procedure: string;
  cost: number;
}

export interface IDoctorProfile {
  id: string;
  name: string;
  specialty: string;
  hospital: string;
  location: string;
  patientVolume: number; // Monthly est.
  pricing: IProcedurePricing[];
  feasibilitySent: boolean;
  feasibilityStatus: 'Not Sent' | 'Pending' | 'Submitted' | 'Rejected';
}

const now = new Date();

export const mockSites: ISite[] = [
  {
    id: 's1',
    name: 'Memorial Sloan Kettering',
    piName: 'Dr. Sarah Jenkins',
    status: 'Ready',
    nextAction: 'Ready for SIV scheduling',
    lastActivityAt: subDays(now, 1),
    feasibilityComplete: true,
    documentsCompleted: 5,
    documentsTotal: 5,
  },
  {
    id: 's2',
    name: 'Mayo Clinic Rochester',
    piName: 'Dr. Marcus Webb',
    status: 'Blocked',
    blockerReason: 'Missing PI Signature on CDA',
    nextAction: 'Remind PI to sign',
    lastActivityAt: subDays(now, 2),
    feasibilityComplete: true,
    documentsCompleted: 3,
    documentsTotal: 5,
  },
  {
    id: 's3',
    name: 'Johns Hopkins Hospital',
    piName: 'Dr. Elena Rostova',
    status: 'Active',
    nextAction: 'Submit Feasibility',
    lastActivityAt: subDays(now, 0),
    feasibilityComplete: false,
    documentsCompleted: 1,
    documentsTotal: 5,
  },
  {
    id: 's4',
    name: 'UCSF Medical Center',
    piName: 'Dr. James Chen',
    status: 'Invited',
    nextAction: 'Awaiting Site Response',
    lastActivityAt: subDays(now, 5),
    feasibilityComplete: false,
    documentsCompleted: 0,
    documentsTotal: 5,
  },
  {
    id: 's5',
    name: 'MD Anderson',
    piName: 'Dr. William Kraft',
    status: 'Ready',
    nextAction: 'Ready for SIV scheduling',
    lastActivityAt: subDays(now, 3),
    feasibilityComplete: true,
    documentsCompleted: 5,
    documentsTotal: 5,
  },
  {
    id: 's6',
    name: 'Cleveland Clinic',
    piName: 'Dr. Anita Patel',
    status: 'Active',
    nextAction: 'Upload IRB Approval',
    lastActivityAt: subDays(now, 1),
    feasibilityComplete: true,
    documentsCompleted: 4,
    documentsTotal: 5,
  },
  {
    id: 's7',
    name: 'Mass General',
    piName: 'Dr. Robert Glass',
    status: 'Blocked',
    blockerReason: 'Budget Negotiation Stalled',
    nextAction: 'Review Sponsor Counter-offer',
    lastActivityAt: subDays(now, 7),
    feasibilityComplete: true,
    documentsCompleted: 4,
    documentsTotal: 5,
  },
  {
    id: 's8',
    name: 'Dana-Farber',
    piName: 'Dr. Lisa Thorne',
    status: 'Active',
    nextAction: 'Review Contract',
    lastActivityAt: now,
    feasibilityComplete: true,
    documentsCompleted: 2,
    documentsTotal: 5,
  },
];

export const mockStudies: IStudy[] = [
  {
    id: 'study-1',
    protocolId: 'PX-2026-Alpha',
    name: 'Phase IIa Evaluation of PX-2026 in Advanced Solid Tumors',
    phase: 'Phase IIa',
    indication: 'Oncology',
    sites: mockSites,
  },
  {
    id: 'study-2',
    protocolId: 'PX-2027-Beta',
    name: 'Dose Escalation Study of PX-2027',
    phase: 'Phase I',
    indication: 'Immunology',
    sites: [], // Empty for prototype focus
  },
];

export const mockDoctors: IDoctorProfile[] = [
  {
    id: 'doc-1',
    name: 'Dr. Sarah Jenkins',
    specialty: 'Oncology',
    hospital: 'Memorial Sloan Kettering',
    location: 'New York, NY',
    patientVolume: 120,
    pricing: [
      { procedure: 'Initial Consultation', cost: 450 },
      { procedure: 'MRI Scan', cost: 2200 },
      { procedure: 'Biopsy (Standard)', cost: 1500 },
    ],
    feasibilitySent: true,
    feasibilityStatus: 'Submitted',
  },
  {
    id: 'doc-2',
    name: 'Dr. Michael Chang',
    specialty: 'Immunology',
    hospital: 'Mount Sinai Hospital',
    location: 'New York, NY',
    patientVolume: 85,
    pricing: [
      { procedure: 'Initial Consultation', cost: 380 },
      { procedure: 'Blood Panel (Comprehensive)', cost: 850 },
      { procedure: 'Immune Assay', cost: 1200 },
    ],
    feasibilitySent: false,
    feasibilityStatus: 'Not Sent',
  },
  {
    id: 'doc-3',
    name: 'Dr. Elena Rostova',
    specialty: 'Oncology',
    hospital: 'Johns Hopkins Hospital',
    location: 'Baltimore, MD',
    patientVolume: 150,
    pricing: [
      { procedure: 'Initial Consultation', cost: 500 },
      { procedure: 'MRI Scan', cost: 2500 },
      { procedure: 'Biopsy (Advanced)', cost: 2100 },
    ],
    feasibilitySent: true,
    feasibilityStatus: 'Pending',
  },
  {
    id: 'doc-4',
    name: 'Dr. David Kim',
    specialty: 'Cardiology',
    hospital: 'Stanford Medical Center',
    location: 'Palo Alto, CA',
    patientVolume: 200,
    pricing: [
      { procedure: 'Initial Consultation', cost: 600 },
      { procedure: 'Echocardiogram', cost: 1800 },
      { procedure: 'Stress Test', cost: 1100 },
    ],
    feasibilitySent: false,
    feasibilityStatus: 'Not Sent',
  },
  {
    id: 'doc-5',
    name: 'Dr. Lisa Thorne',
    specialty: 'Oncology',
    hospital: 'Dana-Farber',
    location: 'Boston, MA',
    patientVolume: 95,
    pricing: [
      { procedure: 'Initial Consultation', cost: 420 },
      { procedure: 'MRI Scan', cost: 2100 },
      { procedure: 'PET Scan', cost: 3500 },
    ],
    feasibilitySent: true,
    feasibilityStatus: 'Submitted',
  },
  {
    id: 'doc-6',
    name: 'Dr. Arthur Pendleton',
    specialty: 'Neurology',
    hospital: 'Cleveland Clinic',
    location: 'Cleveland, OH',
    patientVolume: 60,
    pricing: [
      { procedure: 'Initial Consultation', cost: 350 },
      { procedure: 'MRI Scan (Brain)', cost: 1900 },
      { procedure: 'EEG', cost: 800 },
    ],
    feasibilitySent: true,
    feasibilityStatus: 'Rejected',
  },
];
