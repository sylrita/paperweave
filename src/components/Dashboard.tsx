import type { PaperSummary, PersonalNote } from "../types";

interface DashboardProps {
  recentPapers: PaperSummary[];
  recentNotes: PersonalNote[];
  papersNeedingInterpretation: PaperSummary[];
  labels?: {
    region: string;
    totalPapers: string;
    needInterpretation: string;
    recentNotes: string;
  };
}

const defaultLabels = {
  region: "Dashboard",
  totalPapers: "Recent papers",
  needInterpretation: "Needs interpretation",
  recentNotes: "Recent notes",
};

export function Dashboard({ recentPapers, recentNotes, papersNeedingInterpretation, labels = defaultLabels }: DashboardProps) {
  return (
    <section className="dashboard" aria-label={labels.region}>
      <div className="dashboard-panel">
        <span>{recentPapers.length}</span>
        <p>{labels.totalPapers}</p>
      </div>
      <div className="dashboard-panel">
        <span>{papersNeedingInterpretation.length}</span>
        <p>{labels.needInterpretation}</p>
      </div>
      <div className="dashboard-panel">
        <span>{recentNotes.length}</span>
        <p>{labels.recentNotes}</p>
      </div>
    </section>
  );
}
