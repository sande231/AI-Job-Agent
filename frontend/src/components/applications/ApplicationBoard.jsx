import { useEffect, useRef, useState } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";

import { boardColumns, boardDropState as dropState } from "../../applications";
import Button from "../ui/Button";
import ApplicationColumn from "./ApplicationColumn";

const DRAG_TYPE = "application/x-application-id";

// The Kanban board. Dragging a card only *asks* for a move: it goes
// through the same requestMove as the menus, so Mark as Applied, the
// "clear the date?" confirmation and the backend's rules all apply, and
// a cancelled or failed move leaves the card where it was. Every card
// also has a menu with "Move to" - the keyboard and touch alternative.
function ApplicationBoard({ applications, now, isPending, selectedId, onOpen, onMove, onDelete }) {
  const [dragging, setDragging] = useState(null);
  const [over, setOver] = useState(null);
  const boardRef = useRef(null);
  // Which columns are on screen, so the column strip and the arrows show
  // that the board continues sideways (it scrolls inside itself).
  const [view, setView] = useState({ first: 0, last: -1, start: true, end: false });
  const columns = boardColumns(applications);
  const dragged = dragging === null ? null : applications.find((application) => application.id === dragging) || null;

  const measure = () => {
    const board = boardRef.current;
    if (!board) return;
    const left = board.scrollLeft;
    const right = left + board.clientWidth;
    const cols = [...board.querySelectorAll(":scope > .board-column")];
    const visible = cols
      .map((col, index) => ({ index, from: col.offsetLeft - board.offsetLeft, to: col.offsetLeft - board.offsetLeft + col.offsetWidth }))
      .filter((col) => col.to - 24 > left && col.from + 24 < right)
      .map((col) => col.index);
    const next = {
      first: visible.length ? visible[0] : 0,
      last: visible.length ? visible[visible.length - 1] : -1,
      start: left <= 2,
      end: right >= board.scrollWidth - 2,
    };
    setView((current) =>
      current.first === next.first && current.last === next.last && current.start === next.start && current.end === next.end ? current : next,
    );
  };

  const measureRef = useRef(measure);

  useEffect(() => {
    measureRef.current = measure;
  });

  // Measured when the board's size changes (and once when it appears).
  useEffect(() => {
    const board = boardRef.current;
    if (!board || typeof ResizeObserver === "undefined") return undefined;
    const observer = new ResizeObserver(() => measureRef.current());
    observer.observe(board);
    return () => observer.disconnect();
  }, []);

  const scrollToColumn = (index) => {
    const board = boardRef.current;
    const col = board?.querySelectorAll(":scope > .board-column")[index];
    if (!board || !col) return;
    const padding = parseFloat(getComputedStyle(board).scrollPaddingLeft) || 0;
    board.scrollTo({ left: col.offsetLeft - board.offsetLeft - padding, behavior: "smooth" });
  };

  const step = (direction) => {
    const target = direction > 0 ? Math.min(columns.length - 1, view.first + 1) : Math.max(0, view.first - 1);
    scrollToColumn(target);
  };

  const endDrag = () => {
    setDragging(null);
    setOver(null);
  };

  const cardDragProps = (application) =>
    isPending(application.id)
      ? { draggable: false }
      : {
          draggable: true,
          onDragStart: (event) => {
            event.dataTransfer.effectAllowed = "move";
            event.dataTransfer.setData(DRAG_TYPE, String(application.id));
            event.dataTransfer.setData("text/plain", application.title || "Application");
            setDragging(application.id);
          },
          onDragEnd: endDrag,
        };

  const dragHandlers = (column) => {
    const state = dropState(dragged, column);
    const accepts = state === "allowed" || state === "confirm";

    return {
      onDragOver: (event) => {
        if (!dragged) return;
        if (accepts) {
          event.preventDefault();
          event.dataTransfer.dropEffect = "move";
        } else {
          event.dataTransfer.dropEffect = "none";
        }
        if (over !== column.status) setOver(column.status);
      },
      onDragLeave: (event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) {
          setOver((current) => (current === column.status ? null : current));
        }
      },
      onDrop: (event) => {
        event.preventDefault();
        const id = Number(event.dataTransfer.getData(DRAG_TYPE));
        const application = applications.find((item) => item.id === id) || dragged;
        endDrag();

        if (application && accepts) {
          onMove(application, column.status);
        }
      },
    };
  };

  return (
    <div className={`app-board-wrap${view.start ? "" : " more-left"}${view.end ? "" : " more-right"}`}>
      <p className="sr-only">Drag a card to another column, or use the card&apos;s actions menu and choose Move to.</p>
      <nav className="board-nav" aria-label="Board columns">
        <Button
          variant="secondary"
          size="sm"
          icon={ChevronLeft}
          iconOnly
          className="board-nav-arrow"
          onClick={() => step(-1)}
          disabled={view.start}
          aria-label="Previous column"
        />
        <ol className="board-nav-list">
          {columns.map((column, index) => {
            const visible = index >= view.first && index <= view.last;
            return (
              <li key={column.status}>
                <button
                  type="button"
                  className={`board-nav-chip${visible ? " is-visible" : ""}${column.legacy ? " is-legacy" : ""}`}
                  onClick={() => scrollToColumn(index)}
                  aria-current={index === view.first ? "true" : undefined}
                >
                  {column.status}
                  <span className="board-nav-count">{column.applications.length}</span>
                </button>
              </li>
            );
          })}
        </ol>
        <Button
          variant="secondary"
          size="sm"
          icon={ChevronRight}
          iconOnly
          className="board-nav-arrow"
          onClick={() => step(1)}
          disabled={view.end}
          aria-label="Next column"
        />
      </nav>
      <div ref={boardRef} className={`app-board${dragged ? " is-dragging" : ""}`} onScroll={measure}>
        {columns.map((column) => (
          <ApplicationColumn
            key={column.status}
            status={column.status}
            legacy={column.legacy}
            applications={column.applications}
            now={now}
            isPending={isPending}
            selectedId={selectedId}
            drop={dropState(dragged, column)}
            over={over === column.status}
            onOpen={onOpen}
            onMove={onMove}
            onDelete={onDelete}
            dragHandlers={dragHandlers(column)}
            cardDragProps={cardDragProps}
          />
        ))}
      </div>
    </div>
  );
}

export default ApplicationBoard;
