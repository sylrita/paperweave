import { FormEvent, useState } from "react";
import type { PaperRelation, PaperSummary } from "../types";

interface RelationsPanelProps {
  paperId: string;
  papers: PaperSummary[];
  relations: PaperRelation[];
  createRelation: (input: Omit<PaperRelation, "id" | "created_at" | "updated_at" | "created_by" | "is_deleted" | "ai_score" | "ai_confidence" | "ai_model" | "ai_generated_at" | "problem_overlap" | "method_similarity" | "lineage_strength" | "generation_status" | "user_locked">) => Promise<PaperRelation>;
  updateRelation: (id: string, input: Partial<Pick<PaperRelation, "relation_type" | "explanation" | "evidence_text">>) => Promise<PaperRelation>;
  deleteRelation: (id: string) => Promise<unknown>;
  onChanged: () => void;
  labels?: {
    heading: string;
    targetPaper: string;
    selectPaper: string;
    relationType: string;
    relatedTo: string;
    buildsOn: string;
    contrastsWith: string;
    usesMethod: string;
    explanation: string;
    evidence: string;
    add: string;
    adding: string;
    edit: string;
    delete: string;
    editRelationType: string;
    editExplanation: string;
    editEvidence: string;
    save: string;
  };
}

const defaultLabels = {
  heading: "Relations",
  targetPaper: "Target paper",
  selectPaper: "Select paper",
  relationType: "Relation type",
  relatedTo: "Related to",
  buildsOn: "Builds on",
  contrastsWith: "Contrasts with",
  usesMethod: "Uses method",
  explanation: "Explanation",
  evidence: "Evidence",
  add: "Add relation",
  adding: "Adding",
  edit: "Edit relation",
  delete: "Delete relation",
  editRelationType: "Edit relation type",
  editExplanation: "Edit explanation",
  editEvidence: "Edit evidence",
  save: "Save relation",
};

export function RelationsPanel({ paperId, papers, relations, createRelation, updateRelation, deleteRelation, onChanged, labels = defaultLabels }: RelationsPanelProps) {
  const [targetPaperId, setTargetPaperId] = useState("");
  const [relationType, setRelationType] = useState("RELATED_TO");
  const [explanation, setExplanation] = useState("");
  const [evidenceText, setEvidenceText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [editingRelationId, setEditingRelationId] = useState<string | null>(relations[0]?.id ?? null);
  const editingRelation = relations.find((relation) => relation.id === editingRelationId) ?? null;
  const [editRelationType, setEditRelationType] = useState(editingRelation?.relation_type ?? "RELATED_TO");
  const [editExplanation, setEditExplanation] = useState(editingRelation?.explanation ?? "");
  const [editEvidenceText, setEditEvidenceText] = useState(editingRelation?.evidence_text ?? "");

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!targetPaperId || !explanation.trim()) return;

    setIsSubmitting(true);
    setError(null);
    try {
      await createRelation({
        source_paper_id: paperId,
        target_paper_id: targetPaperId,
        relation_type: relationType,
        explanation: explanation.trim(),
        evidence_text: evidenceText.trim() || null,
      });
      setTargetPaperId("");
      setExplanation("");
      setEvidenceText("");
      onChanged();
    } catch (caughtError) {
      setError(caughtError instanceof Error ? caughtError.message : "Unable to add relation.");
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleDelete(relationId: string) {
    setError(null);
    try {
      await deleteRelation(relationId);
      onChanged();
    } catch (caughtError) {
      setError(caughtError instanceof Error ? caughtError.message : "Unable to delete relation.");
    }
  }

  function beginEdit(relation: PaperRelation) {
    setEditingRelationId(relation.id);
    setEditRelationType(relation.relation_type);
    setEditExplanation(relation.explanation);
    setEditEvidenceText(relation.evidence_text ?? "");
  }

  async function handleUpdate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!editingRelation || !editExplanation.trim()) return;

    setError(null);
    try {
      await updateRelation(editingRelation.id, {
        relation_type: editRelationType,
        explanation: editExplanation.trim(),
        evidence_text: editEvidenceText.trim() || null,
      });
      onChanged();
    } catch (caughtError) {
      setError(caughtError instanceof Error ? caughtError.message : "Unable to update relation.");
    }
  }

  function relatedPaperLabel(relation: PaperRelation) {
    const relatedPaperId = relation.source_paper_id === paperId ? relation.target_paper_id : relation.source_paper_id;
    const paper = papers.find((candidate) => candidate.id === relatedPaperId);
    return paper?.title || paper?.arxiv_id || "Untitled paper";
  }

  return (
    <section aria-labelledby="relations-heading">
      <h3 id="relations-heading">{labels.heading}</h3>
      <ul className="relation-list">
        {relations.map((relation) => (
          <li key={relation.id}>
            <strong>{relatedPaperLabel(relation)}</strong>{" "}
            <span>{relation.relation_type}</span>: {relation.explanation}
            {relation.evidence_text && <span> ({relation.evidence_text})</span>}
            <button className="secondary-button" type="button" onClick={() => beginEdit(relation)}>{labels.edit}</button>
            <button className="secondary-button" type="button" onClick={() => { void handleDelete(relation.id); }}>{labels.delete}</button>
          </li>
        ))}
      </ul>
      {editingRelation && (
        <form className="form-grid" onSubmit={handleUpdate}>
          <label className="field">{labels.editRelationType}
            <select value={editRelationType} onChange={(event) => setEditRelationType(event.target.value)}>
              <option value="RELATED_TO">{labels.relatedTo}</option>
              <option value="BUILDS_ON">{labels.buildsOn}</option>
              <option value="CONTRASTS_WITH">{labels.contrastsWith}</option>
              <option value="USES_METHOD">{labels.usesMethod}</option>
            </select>
          </label>
          <label className="field">{labels.editExplanation}
            <textarea value={editExplanation} onChange={(event) => setEditExplanation(event.target.value)} />
          </label>
          <label className="field">{labels.editEvidence}
            <textarea value={editEvidenceText} onChange={(event) => setEditEvidenceText(event.target.value)} />
          </label>
          <button className="primary-button" type="submit">{labels.save}</button>
        </form>
      )}
      <form className="form-grid" onSubmit={handleSubmit}>
        <label className="field">{labels.targetPaper}
          <select value={targetPaperId} onChange={(event) => setTargetPaperId(event.target.value)}>
            <option value="">{labels.selectPaper}</option>
            {papers.filter((paper) => paper.id !== paperId).map((paper) => (
              <option key={paper.id} value={paper.id}>{paper.title || paper.arxiv_id || "Untitled paper"}</option>
            ))}
          </select>
        </label>
        <label className="field">{labels.relationType}
          <select value={relationType} onChange={(event) => setRelationType(event.target.value)}>
            <option value="RELATED_TO">{labels.relatedTo}</option>
            <option value="BUILDS_ON">{labels.buildsOn}</option>
            <option value="CONTRASTS_WITH">{labels.contrastsWith}</option>
            <option value="USES_METHOD">{labels.usesMethod}</option>
          </select>
        </label>
        <label className="field">{labels.explanation}
          <textarea value={explanation} onChange={(event) => setExplanation(event.target.value)} />
        </label>
        <label className="field">{labels.evidence}
          <textarea value={evidenceText} onChange={(event) => setEvidenceText(event.target.value)} />
        </label>
        <button className="primary-button" type="submit" disabled={isSubmitting}>{isSubmitting ? labels.adding : labels.add}</button>
      </form>
      {error && <p className="form-error" role="alert">{error}</p>}
    </section>
  );
}
