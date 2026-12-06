import { useEffect, useRef } from "react";

type Props = {
  open: boolean;
  title: string;
  message: string;
  warningExtra?: string;
  confirmLabel: string;
  cancelLabel: string;
  onConfirm: () => void;
  onCancel: () => void;
};

export function ConfirmModal({
  open,
  title,
  message,
  warningExtra,
  confirmLabel,
  cancelLabel,
  onConfirm,
  onCancel,
}: Props) {
  const ref = useRef<HTMLDialogElement | null>(null);

  useEffect(() => {
    const dlg = ref.current;
    if (!dlg) return;
    if (open && !dlg.open) {
      dlg.showModal();
    } else if (!open && dlg.open) {
      dlg.close();
    }
  }, [open]);

  const strong = Boolean(warningExtra);

  return (
    <dialog
      ref={ref}
      className={strong ? "confirm-modal confirm-modal-strong" : "confirm-modal"}
      aria-labelledby="confirm-modal-title"
      onCancel={(ev) => {
        // Esc: delega ao pai, que controla `open`.
        ev.preventDefault();
        onCancel();
      }}
    >
      <h2 id="confirm-modal-title">{title}</h2>
      <p>{message}</p>
      {warningExtra ? (
        <p className="confirm-warning" role="alert">
          {warningExtra}
        </p>
      ) : null}
      <div className="row-actions confirm-actions">
        <button type="button" onClick={onCancel} autoFocus>
          {cancelLabel}
        </button>
        <button
          type="button"
          className={strong ? "btn-danger" : undefined}
          onClick={onConfirm}
        >
          {confirmLabel}
        </button>
      </div>
    </dialog>
  );
}
