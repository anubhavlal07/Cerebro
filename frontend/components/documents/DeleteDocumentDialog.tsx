"use client";

import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import type { DocumentModel } from "@/lib/documents";

/** Delete-with-confirm dialog; reuses Modal's scrim/focus contract. */
export function DeleteDocumentDialog({
  document,
  isDeleting,
  isError,
  onConfirm,
  onClose,
}: {
  document: DocumentModel | null;
  isDeleting: boolean;
  isError: boolean;
  onConfirm: () => void;
  onClose: () => void;
}) {
  return (
    <Modal
      open={document !== null}
      onClose={onClose}
      title="Remove document"
      size="sm"
    >
      {document ? (
        <div className="flex flex-col gap-4 px-4 py-4">
          <p className="text-sm leading-5 text-ink">
            Remove <b className="font-semibold">{document.filename}</b> from your corpus? Research
            runs will stop retrieving from it. This can&apos;t be undone.
          </p>

          {isError ? (
            <div className="flex items-start gap-3 rounded-[var(--radius-md)] border border-[color-mix(in_oklab,var(--error)_45%,var(--border))] bg-error-tint px-3 py-2.5">
              <span
                aria-hidden="true"
                className="mt-px flex h-[18px] w-[18px] flex-none items-center justify-center rounded-full bg-error text-[12px] font-bold text-[var(--surface)]"
              >
                !
              </span>
              <p className="text-[13px] leading-5 text-ink">
                Couldn&apos;t remove {document.filename}.
              </p>
            </div>
          ) : null}

          <div className="flex items-center justify-end gap-2">
            <Button variant="secondary" onClick={onClose} disabled={isDeleting}>
              Cancel
            </Button>
            <button
              type="button"
              onClick={onConfirm}
              disabled={isDeleting}
              className="inline-flex items-center gap-1.5 rounded-[var(--radius-sm)] border border-[color-mix(in_oklab,var(--error)_45%,var(--border))] bg-error-tint px-3 py-[7px] text-[13px] font-semibold text-error transition-colors hover:bg-[color-mix(in_oklab,var(--error)_18%,var(--surface))] disabled:cursor-not-allowed disabled:opacity-50"
            >
              {isDeleting ? (
                <span className="h-[7px] w-[7px] rounded-full bg-error" aria-hidden="true" />
              ) : null}
              {isError ? "Try again" : "Remove"}
            </button>
          </div>
        </div>
      ) : null}
    </Modal>
  );
}
