import * as Dialog from "@radix-ui/react-dialog";
import type { ReactNode } from "react";

export interface FormDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description?: string;
  /** The form, including its own submit and cancel buttons. */
  children: ReactNode;
}

/** Modal for a short form. Focus is trapped; Escape closes without submitting. */
export function FormDialog({ open, onOpenChange, title, description, children }: FormDialogProps) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 bg-black/40" />
        <Dialog.Content
          className="fixed left-1/2 top-1/2 max-h-[90vh] w-[min(92vw,32rem)] -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-panel bg-surface p-4 shadow-lg"
          {...(description ? {} : { "aria-describedby": undefined })}
        >
          <Dialog.Title className="text-base font-semibold text-ink">{title}</Dialog.Title>
          {description && <Dialog.Description className="mt-1 text-ink-muted">{description}</Dialog.Description>}
          <div className="mt-3">{children}</div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

/** Closes the surrounding FormDialog (use as the cancel button's wrapper). */
export const FormDialogClose = Dialog.Close;
