import { ChevronLeft, ChevronRight } from 'lucide-react';
import type { Page } from '../types';

export function Pagination({
  page,
  onPageChange,
}: {
  page: Page<unknown>;
  onPageChange: (p: number) => void;
}) {
  if (page.pages <= 1) return null;
  const start = (page.page - 1) * page.page_size + 1;
  const end = Math.min(page.page * page.page_size, page.total);

  return (
    <div className="mt-4 flex items-center justify-between border-t border-slate-200 pt-4">
      <p className="text-xs text-slate-500">
        Showing <span className="font-medium text-slate-700">{start}–{end}</span> of{' '}
        <span className="font-medium text-slate-700">{page.total}</span>
      </p>
      <div className="flex items-center gap-2">
        <button
          type="button"
          className="btn-secondary !px-2.5"
          disabled={page.page <= 1}
          onClick={() => onPageChange(page.page - 1)}
          aria-label="Previous page"
        >
          <ChevronLeft className="h-4 w-4" />
        </button>
        <span className="text-xs text-slate-600">
          Page {page.page} of {page.pages}
        </span>
        <button
          type="button"
          className="btn-secondary !px-2.5"
          disabled={page.page >= page.pages}
          onClick={() => onPageChange(page.page + 1)}
          aria-label="Next page"
        >
          <ChevronRight className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
}
