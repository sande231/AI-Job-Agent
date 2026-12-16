import { ChevronLeft, ChevronRight } from "lucide-react";

import Button from "../ui/Button";

// "51-100 of 120" with previous / next. Hidden when everything fits.
function Pagination({ page, pages, start, end, total, onPage, label = "applications" }) {
  if (pages <= 1) {
    return null;
  }

  return (
    <nav className="pagination" aria-label={`Pages of ${label}`}>
      <p className="pagination-text">
        {start}–{end} of {total}
      </p>
      <Button size="sm" variant="secondary" icon={ChevronLeft} onClick={() => onPage(page - 1)} disabled={page <= 1}>
        Previous
      </Button>
      <span className="pagination-page" aria-current="page">
        Page {page} of {pages}
      </span>
      <Button size="sm" variant="secondary" onClick={() => onPage(page + 1)} disabled={page >= pages}>
        Next
        <ChevronRight size={16} aria-hidden="true" />
      </Button>
    </nav>
  );
}

export default Pagination;
