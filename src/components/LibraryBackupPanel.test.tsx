import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { LibraryBackupPanel } from "./LibraryBackupPanel";

const labels = {
  heading: "Library backup",
  export: "Export backup",
  exporting: "Exporting",
  import: "Import backup",
  importing: "Importing",
  exported: "Exported",
  imported: "Imported. Current library was replaced. Restore point",
};

describe("LibraryBackupPanel", () => {
  it("exports a backup and displays the path", async () => {
    const createBackup = vi.fn().mockResolvedValue({ path: "/tmp/paperweave.zip" });
    render(
      <LibraryBackupPanel
        createBackup={createBackup}
        importBackup={vi.fn()}
        onImported={vi.fn()}
        labels={labels}
      />,
    );

    await userEvent.click(screen.getByRole("button", { name: "Export backup" }));

    expect(createBackup).toHaveBeenCalled();
    expect(await screen.findByText("/tmp/paperweave.zip")).toBeInTheDocument();
  });

  it("imports a backup file and notifies the parent", async () => {
    const importBackup = vi.fn().mockResolvedValue({
      imported: true,
      restore_point: "/tmp/restore.zip",
    });
    const onImported = vi.fn();
    render(
      <LibraryBackupPanel
        createBackup={vi.fn()}
        importBackup={importBackup}
        onImported={onImported}
        labels={labels}
      />,
    );

    const file = new File(["backup"], "paperweave.zip", { type: "application/zip" });
    await userEvent.upload(screen.getByLabelText("Import backup"), file);

    await waitFor(() => expect(importBackup).toHaveBeenCalledWith(file));
    expect(onImported).toHaveBeenCalled();
    expect(await screen.findByText(/Imported/)).toBeInTheDocument();
    expect(screen.getByText("/tmp/restore.zip")).toBeInTheDocument();
  });
});
