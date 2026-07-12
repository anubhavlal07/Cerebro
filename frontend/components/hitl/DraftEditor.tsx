"use client";

export function DraftEditor({
  draft,
  editing,
  onChange,
}: {
  draft: string;
  editing: boolean;
  onChange: (draft: string) => void;
}) {
  if (!editing) {
    return (
      <div className="field-value max-h-72 overflow-auto whitespace-pre-wrap">{draft}</div>
    );
  }
  return (
    <textarea
      value={draft}
      onChange={(e) => onChange(e.target.value)}
      rows={16}
      aria-label="Draft report"
      className="field-value is-editing max-h-96 w-full resize-y"
    />
  );
}
