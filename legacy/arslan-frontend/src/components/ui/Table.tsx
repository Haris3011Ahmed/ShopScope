import { HTMLAttributes, TdHTMLAttributes, ThHTMLAttributes } from "react";

export const Table = (props: HTMLAttributes<HTMLTableElement>) => (
  <div className="table-wrap"><table className="t" {...props} /></div>
);
export const THead = (props: HTMLAttributes<HTMLTableSectionElement>) => <thead {...props} />;
export const TBody = (props: HTMLAttributes<HTMLTableSectionElement>) => <tbody {...props} />;
export const TR = (props: HTMLAttributes<HTMLTableRowElement>) => <tr {...props} />;
export const TH = (props: ThHTMLAttributes<HTMLTableCellElement>) => <th {...props} />;
export const TD = (props: TdHTMLAttributes<HTMLTableCellElement>) => <td {...props} />;
