import { useEffect, useId, useRef, type ReactNode } from "react";

interface Props {
  title: string;
  /** Called when the player dismisses the dialog. Without it the dialog stays open. */
  onClose?: () => void;
  /** Near the top, for dialogs in which the keyboard opens. */
  atTop?: boolean;
  children: ReactNode;
}

export function Dialog({ title, onClose, atTop, children }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  useEffect(() => {
    const dialog = ref.current;
    dialog?.showModal();
    return () => dialog?.close();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      className={`${atTop ? "mx-auto mt-14 mb-auto" : "m-auto"} w-[min(22rem,calc(100vw-2rem))] rounded-2xl bg-page p-5 text-text`}
      onCancel={(event) => {
        event.preventDefault();
        onClose?.();
      }}
      onClick={(event) => {
        // The dialog itself is hit only outside its content, on the backdrop.
        const box = ref.current?.getBoundingClientRect();
        if (event.target === ref.current && box && (event.clientY < box.top || event.clientY > box.bottom || event.clientX < box.left || event.clientX > box.right)) onClose?.();
      }}
    >
      <h2 id={titleId} className="mb-4 font-display text-xl text-balance">
        {title}
      </h2>
      {children}
    </dialog>
  );
}
