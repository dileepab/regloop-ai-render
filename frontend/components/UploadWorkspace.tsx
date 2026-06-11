"use client";
import React, { useRef, useState } from "react";
import type { DocumentOut, Run } from "../lib/types";
import { fmtBytes } from "./ui";

interface Props {
  run: Run;
  onUpload: (kind: string, file: File) => Promise<void>;
  onRemove: (docId: string) => Promise<void>;
  onAnalyze: () => Promise<void>;
  analyzing: boolean;
}

function FileChip({ doc, onRemove }: { doc: DocumentOut; onRemove: () => void }) {
  return (
    <div className="file-chip">
      <div className="meta">
        <span>📄</span>
        <span className="fname">{doc.filename}</span>
        <span className="fsize">{fmtBytes(doc.size_bytes)}</span>
      </div>
      <button className="btn danger sm" onClick={onRemove}>
        Remove
      </button>
    </div>
  );
}

function Slot({
  title,
  requirement,
  accept,
  kind,
  docs,
  canAdd,
  onUpload,
  onRemove,
}: {
  title: string;
  requirement: string;
  accept: string;
  kind: string;
  docs: DocumentOut[];
  canAdd: boolean;
  onUpload: (kind: string, file: File) => Promise<void>;
  onRemove: (docId: string) => Promise<void>;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);

  async function handleFiles(files: FileList | null) {
    if (!files || files.length === 0) return;
    setBusy(true);
    try {
      await onUpload(kind, files[0]);
    } finally {
      setBusy(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  const complete = (kind === "policy" && docs.length >= 1) || (kind !== "policy" && docs.length === 1);

  return (
    <div className="slot">
      <h3>
        {complete ? "✅ " : ""}
        {title}
      </h3>
      <div className="req">{requirement}</div>
      {docs.map((d) => (
        <FileChip key={d.id} doc={d} onRemove={() => onRemove(d.id)} />
      ))}
      {canAdd && (
        <>
          <div
            className="dropzone"
            style={{ marginTop: docs.length ? 8 : 0 }}
            onClick={() => inputRef.current?.click()}
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              handleFiles(e.dataTransfer.files);
            }}
          >
            {busy ? "Uploading…" : `Click or drop a ${accept.toUpperCase()} file`}
          </div>
          <input
            ref={inputRef}
            type="file"
            accept={accept === "pdf" ? "application/pdf,.pdf" : ".csv,text/csv"}
            style={{ display: "none" }}
            onChange={(e) => handleFiles(e.target.files)}
          />
        </>
      )}
    </div>
  );
}

export default function UploadWorkspace({ run, onUpload, onRemove, onAnalyze, analyzing }: Props) {
  const regulation = run.documents.filter((d) => d.kind === "regulation");
  const policies = run.documents.filter((d) => d.kind === "policy");
  const matrix = run.documents.filter((d) => d.kind === "matrix");

  const checklist = [
    { ok: regulation.length === 1, label: "One regulatory update PDF" },
    { ok: policies.length >= 1 && policies.length <= 3, label: "One to three policy PDFs" },
    { ok: matrix.length === 1, label: "One responsibility matrix CSV" },
  ];

  const matrixRows = matrix[0]?.parsed?.rows || [];

  return (
    <div className="card">
      <div className="card-head">
        <div>
          <h2>1 · Upload workspace</h2>
          <p>Gather the regulation, internal policies, and ownership matrix to assess. No external integrations required.</p>
        </div>
      </div>
      <div className="card-body">
        <div className="upload-grid">
          <Slot
            title="Regulatory update"
            requirement="Exactly one PDF"
            accept="pdf"
            kind="regulation"
            docs={regulation}
            canAdd={regulation.length < 1}
            onUpload={onUpload}
            onRemove={onRemove}
          />
          <Slot
            title="Internal policies"
            requirement="1–3 PDF documents"
            accept="pdf"
            kind="policy"
            docs={policies}
            canAdd={policies.length < 3}
            onUpload={onUpload}
            onRemove={onRemove}
          />
          <Slot
            title="Responsibility matrix"
            requirement="Exactly one CSV"
            accept="csv"
            kind="matrix"
            docs={matrix}
            canAdd={matrix.length < 1}
            onUpload={onUpload}
            onRemove={onRemove}
          />
          {matrixRows.length > 0 && (
            <div className="slot">
              <h3>Parsed owners</h3>
              <div className="req">From {matrix[0].filename}</div>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Domain</th>
                      <th>Owner</th>
                      <th>Department</th>
                    </tr>
                  </thead>
                  <tbody>
                    {matrixRows.map((r, i) => (
                      <tr key={i}>
                        <td>{r.domain}</td>
                        <td>{r.owner}</td>
                        <td className="muted">{r.department}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>

        <div style={{ marginTop: 22, display: "flex", justifyContent: "space-between", alignItems: "center", gap: 16, flexWrap: "wrap" }}>
          <div style={{ display: "flex", gap: 16, flexWrap: "wrap" }}>
            {checklist.map((c, i) => (
              <span key={i} className={`badge ${c.ok ? "green" : "slate"}`}>
                {c.ok ? "✓" : "○"} {c.label}
              </span>
            ))}
          </div>
          <button className="btn primary" disabled={!run.ready_to_analyze || analyzing} onClick={onAnalyze}>
            {analyzing ? (
              <>
                <span className="spinner" /> Analyzing…
              </>
            ) : (
              "Run analysis →"
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
