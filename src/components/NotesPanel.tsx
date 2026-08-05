import { FormEvent, useState } from "react";
import type { PersonalNote } from "../types";

interface NotesPanelProps {
  paperId: string;
  notes: PersonalNote[];
  addNote: (paperId: string, input: Omit<PersonalNote, "id" | "created_at" | "updated_at" | "paper_id">) => Promise<PersonalNote>;
  onChanged: () => void;
  labels?: {
    heading: string;
    noteType: string;
    noteText: string;
    add: string;
    adding: string;
    idea: string;
    question: string;
    summary: string;
    quote: string;
  };
}

const defaultLabels = {
  heading: "Notes",
  noteType: "Note type",
  noteText: "Note text",
  add: "Add note",
  adding: "Adding",
  idea: "Idea",
  question: "Question",
  summary: "Summary",
  quote: "Quote",
};

export function NotesPanel({ paperId, notes, addNote, onChanged, labels = defaultLabels }: NotesPanelProps) {
  const [rawText, setRawText] = useState("");
  const [noteType, setNoteType] = useState("idea");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!rawText.trim()) return;

    setIsSubmitting(true);
    setError(null);
    try {
      await addNote(paperId, { raw_text: rawText, note_type: noteType, source_context: "detail page" });
      setRawText("");
      onChanged();
    } catch (caughtError) {
      setError(caughtError instanceof Error ? caughtError.message : "Unable to add note.");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <section aria-labelledby="notes-heading">
      <h3 id="notes-heading">{labels.heading}</h3>
      <ul>
        {notes.map((note) => <li key={note.id}><strong>{note.note_type}</strong>: {note.raw_text}</li>)}
      </ul>
      <form className="form-grid" onSubmit={handleSubmit}>
        <label className="field">{labels.noteType}
          <select value={noteType} onChange={(event) => setNoteType(event.target.value)}>
            <option value="idea">{labels.idea}</option>
            <option value="question">{labels.question}</option>
            <option value="summary">{labels.summary}</option>
            <option value="quote">{labels.quote}</option>
          </select>
        </label>
        <label className="field full-span">{labels.noteText}
          <textarea value={rawText} onChange={(event) => setRawText(event.target.value)} />
        </label>
        <button className="primary-button" type="submit" disabled={isSubmitting}>{isSubmitting ? labels.adding : labels.add}</button>
      </form>
      {error && <p className="form-error" role="alert">{error}</p>}
    </section>
  );
}
