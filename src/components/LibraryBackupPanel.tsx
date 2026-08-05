import { ChangeEvent, useRef, useState } from "react";

interface LibraryBackupPanelProps {
  createBackup: () => Promise<{ path: string }>;
  importBackup: (file: File) => Promise<{ imported: boolean; restore_point: string }>;
  onImported: () => void;
  labels: {
    heading: string;
    export: string;
    exporting: string;
    import: string;
    importing: string;
    exported: string;
    imported: string;
  };
}

export function LibraryBackupPanel({ createBackup, importBackup, onImported, labels }: LibraryBackupPanelProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [exportPath, setExportPath] = useState<string | null>(null);
  const [restorePoint, setRestorePoint] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isExporting, setIsExporting] = useState(false);
  const [isImporting, setIsImporting] = useState(false);

  async function handleExport() {
    setIsExporting(true);
    setError(null);
    try {
      const result = await createBackup();
      setExportPath(result.path);
    } catch (caughtError) {
      setError(caughtError instanceof Error ? caughtError.message : "Unable to export backup.");
    } finally {
      setIsExporting(false);
    }
  }

  async function handleImport(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    setIsImporting(true);
    setError(null);
    try {
      const result = await importBackup(file);
      setRestorePoint(result.restore_point);
      onImported();
    } catch (caughtError) {
      setError(caughtError instanceof Error ? caughtError.message : "Unable to import backup.");
    } finally {
      setIsImporting(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  return (
    <section className="library-backup-panel" aria-labelledby="library-backup-heading">
      <h3 id="library-backup-heading">{labels.heading}</h3>
      <div className="library-backup-actions">
        <button type="button" className="secondary-button compact-button" onClick={() => { void handleExport(); }} disabled={isExporting || isImporting}>
          {isExporting ? labels.exporting : labels.export}
        </button>
        <label className="secondary-button compact-button file-button">
          {isImporting ? labels.importing : labels.import}
          <input ref={inputRef} type="file" accept=".zip,application/zip" aria-label={labels.import} onChange={(event) => { void handleImport(event); }} disabled={isExporting || isImporting} />
        </label>
      </div>
      {exportPath && <p role="status">{labels.exported}: <span>{exportPath}</span></p>}
      {restorePoint && <p role="status">{labels.imported}: <span>{restorePoint}</span></p>}
      {error && <p className="form-error" role="alert">{error}</p>}
    </section>
  );
}
