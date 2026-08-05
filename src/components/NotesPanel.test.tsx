import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { NotesPanel } from "./NotesPanel";

describe("NotesPanel", () => {
  it("appends a note with verbatim text", async () => {
    const addNote = vi.fn().mockResolvedValue({
      id: "n1",
      raw_text: "This may help failure recovery.",
      note_type: "idea",
      created_at: "2026-07-14T00:00:00Z",
    });

    render(<NotesPanel paperId="p1" notes={[]} addNote={addNote} onChanged={vi.fn()} />);
    await userEvent.type(screen.getByLabelText("Note text"), "This may help failure recovery.");
    await userEvent.click(screen.getByRole("button", { name: "Add note" }));

    await waitFor(() => expect(addNote).toHaveBeenCalledWith("p1", {
      raw_text: "This may help failure recovery.",
      note_type: "idea",
      source_context: "detail page",
    }));
  });
});
