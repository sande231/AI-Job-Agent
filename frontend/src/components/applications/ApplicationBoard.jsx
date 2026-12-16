import { useState } from "react";

import { boardColumns, boardDropState as dropState } from "../../applications";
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
  const columns = boardColumns(applications);
  const dragged = dragging === null ? null : applications.find((application) => application.id === dragging) || null;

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
    <div className="app-board-wrap">
      <p className="sr-only">Drag a card to another column, or use the card&apos;s actions menu and choose Move to.</p>
      <div className={`app-board${dragged ? " is-dragging" : ""}`}>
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
