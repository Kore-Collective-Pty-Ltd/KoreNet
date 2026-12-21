import { useEffect, useRef } from 'react';

export interface GridDetail {
  title: string;
  fields: ReadonlyArray<readonly [label: string, value: string | number]>;
}

export function GridDetailDialog({ detail, onClose }: { detail: GridDetail; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    if (dialog.current && !dialog.current.open) dialog.current.showModal();
  }, []);

  return (
    <dialog ref={dialog} className="grid-detail-dialog" aria-labelledby="grid-detail-title" onClose={onClose}>
      <header>
        <h2 id="grid-detail-title">{detail.title}</h2>
        <form method="dialog"><button type="submit">Close</button></form>
      </header>
      <dl>
        {detail.fields.map(([label, value]) => (
          <div key={label}><dt>{label}</dt><dd>{value}</dd></div>
        ))}
      </dl>
    </dialog>
  );
}
