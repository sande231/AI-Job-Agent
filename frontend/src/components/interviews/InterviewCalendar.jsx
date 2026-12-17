import { useEffect, useRef } from "react";
import { CalendarX2, ChevronLeft, ChevronRight } from "lucide-react";

import { WEEKDAYS, addMonths, calendarEvent, itemsByDay, monthGrid, monthLabel, monthStart, moveFocus, parseDayKey } from "../../interviews";
import { countLabel } from "../../text";
import Button from "../ui/Button";
import EmptyState from "../ui/EmptyState";
import InterviewCard from "./InterviewCard";

const SHOWN_PER_DAY = 2;

// The day's label for screen readers names every interview in full.
function dayLabel(date, dayItems, isToday) {
  const text = date.toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric", year: "numeric" });
  const list = dayItems.map((item) => calendarEvent(item).full).join("; ");
  return `${text}${isToday ? ", today" : ""}${dayItems.length ? `, ${countLabel(dayItems.length, "interview")}: ${list}` : ", no interviews"}`;
}

const LEGEND = [
  { tone: "", label: "Scheduled" },
  { tone: "is-completed", label: "Completed" },
  { tone: "is-cancelled", label: "Cancelled (crossed out)" },
  { tone: "is-untimed", label: "Time not set (dashed)" },
];

// Phones show dots instead of chips, so the legend shows the same dots.
const PHONE_LEGEND = [
  { tone: "", label: "Scheduled" },
  { tone: "is-completed", label: "Completed" },
  { tone: "is-cancelled", label: "Cancelled" },
  { tone: "is-untimed", label: "Time not set (hollow)" },
];

// Month calendar and the agenda of the selected day. Arrow keys move
// between days (Home/End: week, PageUp/PageDown: month, with Shift: year);
// moving past the month turns the page. A date without a time says
// "Time not set" - never "all day" and never an invented time. Hovering
// or focusing a day shows every interview on it in full.
function InterviewCalendar({ items, month, onMonthChange, selected, onSelect, now, onOpen, onAction, isBusy, phone }) {
  const gridRef = useRef(null);
  const focusNext = useRef(false);
  const byDay = itemsByDay(items);
  const cells = monthGrid(month, now);
  const selectedDate = parseDayKey(selected) || now;
  const agenda = byDay.get(selected) || [];
  const undated = items.filter((item) => !item.moment || item.moment.invalid).length;
  const monthCount = cells.filter((cell) => cell.inMonth).reduce((total, cell) => total + (byDay.get(cell.key)?.length || 0), 0);

  useEffect(() => {
    if (!focusNext.current) return;
    focusNext.current = false;
    gridRef.current?.querySelector(`[data-day="${selected}"]`)?.focus();
  }, [selected, month]);

  const choose = (key, { focus = false } = {}) => {
    const date = parseDayKey(key);
    if (!date) return;
    if (date.getMonth() !== month.getMonth() || date.getFullYear() !== month.getFullYear()) onMonthChange(monthStart(date));
    focusNext.current = focus;
    onSelect(key);
  };

  const onKeyDown = (event) => {
    const next = moveFocus(event.key, selected, { shift: event.shiftKey });
    if (!next) return;
    event.preventDefault();
    choose(next, { focus: true });
  };

  const goToday = () => {
    onMonthChange(monthStart(now));
    onSelect(cells.find((cell) => cell.isToday)?.key || `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`);
  };

  const turn = (step) => {
    const target = addMonths(month, step);
    onMonthChange(target);
    const day = Math.min(selectedDate.getDate(), new Date(target.getFullYear(), target.getMonth() + 1, 0).getDate());
    onSelect(`${target.getFullYear()}-${String(target.getMonth() + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`);
  };

  return (
    <div className="iv-calendar-layout">
      <section className="iv-calendar" aria-labelledby="iv-month-title">
        <div className="iv-calendar-head">
          <h2 id="iv-month-title" className="iv-month-title" aria-live="polite">
            {monthLabel(month)}
            <span className="iv-month-count">{countLabel(monthCount, "interview")}</span>
          </h2>
          <div className="iv-month-nav">
            <Button variant="ghost" size="sm" iconOnly icon={ChevronLeft} onClick={() => turn(-1)}>
              Previous month
            </Button>
            <Button variant="secondary" size="sm" onClick={goToday}>
              Today
            </Button>
            <Button variant="ghost" size="sm" iconOnly icon={ChevronRight} onClick={() => turn(1)}>
              Next month
            </Button>
          </div>
        </div>

        <table ref={gridRef} className="iv-grid" role="grid" aria-labelledby="iv-month-title" onKeyDown={onKeyDown}>
          <thead>
            <tr>
              {WEEKDAYS.map((day) => (
                <th key={day} scope="col" abbr={day}>
                  <span aria-hidden="true">{phone ? day[0] : day}</span>
                  <span className="sr-only">{day}</span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {Array.from({ length: 6 }, (_, week) => (
              <tr key={week}>
                {cells.slice(week * 7, week * 7 + 7).map((cell) => {
                  const dayItems = byDay.get(cell.key) || [];
                  const isSelected = cell.key === selected;
                  const extra = dayItems.length - SHOWN_PER_DAY;
                  const events = dayItems.map(calendarEvent);
                  return (
                    <td key={cell.key} role="gridcell" aria-selected={isSelected} className={`iv-day${cell.inMonth ? "" : " is-outside"}${cell.isToday ? " is-today" : ""}${isSelected ? " is-selected" : ""}${dayItems.length ? " has-items" : ""}`}>
                      <button type="button" className="iv-day-button" data-day={cell.key} tabIndex={isSelected ? 0 : -1} aria-label={dayLabel(cell.date, dayItems, cell.isToday)} aria-current={cell.isToday ? "date" : undefined} onClick={() => choose(cell.key)}>
                        <span className="iv-day-number" aria-hidden="true">
                          {cell.day}
                        </span>
                        {phone ? (
                          dayItems.length > 0 && (
                            <span className="iv-day-dots" aria-hidden="true">
                              {dayItems.slice(0, 3).map((item) => (
                                <span key={item.key} className={`iv-dot${item.state === "cancelled" ? " is-cancelled" : ""}${item.state === "completed" ? " is-completed" : ""}${item.moment?.hasTime ? "" : " is-untimed"}`} />
                              ))}
                            </span>
                          )
                        ) : (
                          <span className="iv-day-items" aria-hidden="true">
                            {dayItems.slice(0, SHOWN_PER_DAY).map((item, index) => (
                              <span key={item.key} className={`iv-chip${item.state === "cancelled" ? " is-cancelled" : ""}${item.state === "completed" ? " is-completed" : ""}${events[index].hasTime ? "" : " is-untimed"}`} title={events[index].full}>
                                <span className="iv-chip-time">{events[index].time}</span>
                                <span className="iv-chip-name">{events[index].company}</span>
                              </span>
                            ))}
                            {extra > 0 && <span className="iv-chip-more">+{extra} more</span>}
                          </span>
                        )}
                      </button>
                      {!phone && dayItems.length > 0 && (
                        <div className="iv-day-popover" aria-hidden="true">
                          <strong>{cell.date.toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric" })}</strong>
                          <ul>
                            {events.map((event, index) => (
                              <li key={dayItems[index].key} className={event.state ? `is-${event.state}` : ""}>
                                {event.full}
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
        <ul className="iv-legend" aria-label={phone ? "What the calendar dots mean" : "What the calendar colors mean"}>
          {(phone ? PHONE_LEGEND : LEGEND).map((entry) => (
            <li key={entry.label}>
              <span className={phone ? `iv-dot ${entry.tone}` : `iv-legend-swatch iv-chip ${entry.tone}`} aria-hidden="true" />
              {entry.label}
            </li>
          ))}
        </ul>
        <p className="iv-calendar-hint">
          {phone ? "Tap a date to view your interviews." : "Use the arrow keys to move between days; hover or focus a day to see its interviews in full."}{" "}
          {undated > 0 && `${countLabel(undated, "interview")} without a usable date ${undated === 1 ? "is" : "are"} only in the List view.`}
        </p>
      </section>

      <section className="iv-agenda" aria-labelledby="iv-agenda-title" aria-live="polite">
        <h2 id="iv-agenda-title" className="iv-agenda-title">
          {selectedDate.toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric" })}
          <span className="iv-group-count">{agenda.length}</span>
        </h2>
        {agenda.length === 0 ? (
          <EmptyState compact icon={CalendarX2} title="No interviews on this day" description="Choose another day, or use Schedule interview." />
        ) : (
          <ul className="iv-group-items">
            {agenda.map((item) => (
              <li key={item.key}>
                <InterviewCard item={item} now={now} onOpen={onOpen} onAction={onAction} busy={isBusy(item)} compact />
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

export default InterviewCalendar;
