import { X } from "lucide-react";
import { useEffect, useId, useRef, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Button, IconButton } from "./button";
import { cx } from "./cx";

interface DialogProps {
  open: boolean;
  onClose: () => void;
  title: string;
  /** Hidden when the content itself opens with a heading. */
  bare?: boolean;
  wide?: boolean;
  children: ReactNode;
  footer?: ReactNode;
}

/** The browser's own modal: it traps focus, closes on Escape and gives focus back to where it came from. */
export function Dialog({ open, onClose, title, bare, wide, children, footer }: DialogProps) {
  const { t } = useTranslation();
  const box = useRef<HTMLDialogElement>(null);
  const id = useId();
  useEffect(() => {
    const dialog = box.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);
  return (
    <dialog
      ref={box}
      aria-labelledby={id}
      onClose={onClose}
      onCancel={(event) => event.target === box.current || event.stopPropagation()}
      onClick={(event) => event.target === box.current && onClose()}
      className={cx("sheet rounded-sheet border border-line bg-surface p-0 text-text shadow-lift", wide ? "w-[min(60rem,94vw)]" : "w-[min(34rem,94vw)]")}
    >
      {open ? (
        <div className="flex max-h-[inherit] flex-col">
          <header className={cx("flex items-center justify-between gap-4 ps-6 pe-3 pt-4", bare && "sr-only")}>
            <h2 id={id} className="text-lg">{title}</h2>
            <IconButton icon={X} label={t("common.do.close")} onClick={onClose} />
          </header>
          <div className={cx("overflow-y-auto overscroll-contain px-6", bare ? "p-0!" : "py-4")}>{children}</div>
          {footer ? <footer className="flex flex-wrap justify-end gap-3 border-t border-line px-6 py-4">{footer}</footer> : null}
        </div>
      ) : null}
    </dialog>
  );
}

export function Confirm({ open, onClose, title, body, action, onConfirm, busy, danger }: {
  open: boolean; onClose: () => void; title: string; body: ReactNode; action: string; onConfirm: () => void; busy?: boolean; danger?: boolean;
}) {
  const { t } = useTranslation();
  return (
    <Dialog
      open={open}
      onClose={onClose}
      title={title}
      footer={
        <>
          <Button onClick={onClose}>{t("common.do.cancel")}</Button>
          <Button tone={danger ? "danger" : "primary"} busy={busy ?? false} onClick={onConfirm}>{action}</Button>
        </>
      }
    >
      <div className="text-muted">{body}</div>
    </Dialog>
  );
}
