import { FormEvent, useState } from "react";
import type { ImportResult } from "../types";

interface ImportConsoleProps {
  createImport: (inputText: string) => Promise<ImportResult>;
  onImported: (paperId: string) => void;
  labels?: {
    section: string;
    paperInput: string;
    placeholder: string;
    importAction: string;
    importingAction: string;
  };
}

const defaultLabels = {
  section: "Import paper",
  paperInput: "Paper input",
  placeholder: "arXiv ID or papers.cool URL",
  importAction: "Import",
  importingAction: "Importing",
};

export function ImportConsole({ createImport, onImported, labels = defaultLabels }: ImportConsoleProps) {
  const [inputText, setInputText] = useState("");
  const [status, setStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!inputText.trim()) return;

    setIsSubmitting(true);
    setError(null);
    try {
      const result = await createImport(inputText.trim());
      setStatus(result.status);
      if (result.paper) {
        onImported(result.paper.id);
      }
      setInputText("");
    } catch (caughtError) {
      setError(caughtError instanceof Error ? caughtError.message : "Unable to import paper.");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <section className="import-console" aria-label={labels.section}>
      <form onSubmit={handleSubmit} className="import-form">
        <label htmlFor="paper-input">{labels.paperInput}</label>
        <div className="import-controls">
          <input
            id="paper-input"
            aria-label={labels.paperInput}
            value={inputText}
            onChange={(event) => setInputText(event.target.value)}
            placeholder={labels.placeholder}
          />
          <button type="submit" disabled={isSubmitting}>{isSubmitting ? labels.importingAction : labels.importAction}</button>
        </div>
      </form>
      {status && <p className="import-status" role="status">{status}</p>}
      {error && <p className="form-error" role="alert">{error}</p>}
    </section>
  );
}
