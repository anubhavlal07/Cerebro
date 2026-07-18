import { fireEvent, render, screen } from "@testing-library/react";

import { Uploader } from "@/components/documents/Uploader";
import { MAX_FILE_BYTES } from "@/lib/documents";

const mockMutate = jest.fn();
jest.mock("@/lib/queries", () => ({
  useUploadDocuments: () => ({ mutate: mockMutate, isPending: false }),
}));

function pick(files: File[]): void {
  const input = screen.getByLabelText("Choose files to add to your corpus");
  fireEvent.change(input, { target: { files } });
}

function oversizeFile(name: string, type: string): File {
  const file = new File(["x"], name, { type });
  Object.defineProperty(file, "size", { value: MAX_FILE_BYTES + 1 });
  return file;
}

describe("Uploader client-side validation", () => {
  beforeEach(() => mockMutate.mockClear());

  it("rejects an unsupported file type with the spec copy and does not upload", () => {
    render(<Uploader />);
    pick([new File(["x"], "malware.exe", { type: "text/plain" })]);

    expect(
      screen.getByText("malware.exe isn't a supported type. Use PDF, DOCX, TXT, or MD."),
    ).toBeInTheDocument();
    expect(mockMutate).not.toHaveBeenCalled();
  });

  it("rejects an oversize file with the 25 MB limit copy and does not upload", () => {
    render(<Uploader />);
    pick([oversizeFile("huge.pdf", "application/pdf")]);

    expect(screen.getByText(/The limit is 25 MB per file\./)).toBeInTheDocument();
    expect(mockMutate).not.toHaveBeenCalled();
  });

  it("accepts a valid file and sends it to the upload mutation", () => {
    render(<Uploader />);
    const ok = new File(["hello world"], "notes.txt", { type: "text/plain" });
    pick([ok]);

    expect(mockMutate).toHaveBeenCalledTimes(1);
    const [sent] = mockMutate.mock.calls[0];
    expect(sent).toEqual([ok]);
  });
});
