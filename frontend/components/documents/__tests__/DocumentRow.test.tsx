import { render, screen } from "@testing-library/react";

import { DocumentRow } from "@/components/documents/DocumentRow";
import type { DocumentModel, IngestionStatus } from "@/lib/documents";

jest.mock("@/lib/queries", () => ({
  useReingestDocument: () => ({ mutate: jest.fn(), isPending: false }),
}));

function makeDoc(status: IngestionStatus): DocumentModel {
  return {
    id: "d1",
    filename: "paper.pdf",
    mime_type: "application/pdf",
    size_bytes: 2_400_000,
    status,
    error: null,
    page_count: 3,
    chunk_count: 12,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  };
}

describe("DocumentRow status -> pill mapping", () => {
  it.each<[IngestionStatus, string]>([
    ["pending", "queued"],
    ["extracting", "extracting"],
    ["chunking", "chunking"],
    ["embedding", "embedding"],
    ["ready", "ready"],
    ["failed", "failed"],
  ])("renders the %s status as the '%s' pill", (status, label) => {
    render(<DocumentRow doc={makeDoc(status)} isRemoving={false} onRequestDelete={() => {}} />);
    expect(screen.getByText(label)).toBeInTheDocument();
  });

  it("shows page/chunk counts once ready", () => {
    render(<DocumentRow doc={makeDoc("ready")} isRemoving={false} onRequestDelete={() => {}} />);
    expect(screen.getByText(/3 pages · 12 chunks/)).toBeInTheDocument();
  });

  it("prefers the 'removing' pill while a delete is in flight", () => {
    render(<DocumentRow doc={makeDoc("ready")} isRemoving onRequestDelete={() => {}} />);
    expect(screen.getByText("removing")).toBeInTheDocument();
    expect(screen.queryByText("ready")).not.toBeInTheDocument();
  });
});
