import { useEffect, useRef } from "react";
import { CalendarX2, ChevronLeft, ChevronRight } from "lucide-react";

import { WEEKDAYS, addMonths, formatTime, itemCompany, itemsByDay, monthGrid, monthLabel, monthStart, moveFocus, parseDayKey } from "../../interviews";
import { countLabel } from "../../text";
import Button from "../ui/Button";
import EmptyState from "../ui/EmptyState";
import InterviewCard from "./InterviewCard";

const SHOWN_PER_DAY = 2;

function chipText(item) {
  const time = item.moment.hasTime ? formatTime(item.moment.date) : "All day";
  return `${time} ${itemCompany(item)}`;
}

function dayLabel(date, count, isToday) {
  const text = date.toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric", year: "numeric" });
  return `${text}${isToday ? ", today" : ""}${count ? `, ${countLabel(count, "interview")}` : ", no interviews"}`;
}

// Month calendar and the agenda of the selected day. Arrow keys move
// between days (Home/End: week, PageUp/PageDown: month, with Shift: year);
// moving past the month turns the page. A date without a time is shown
// as "All day" - never at an invented time.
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
                  return (
                    <td key={cell.key} role="gridcell" aria-selected={isSelected} className={`iv-day${cell.inMonth ? "" : " is-outside"}${cell.isToday ? " is-today" : ""}${isSelected ? " is-selected" : ""}${dayItems.length ? " has-items" : ""}`}>
                      <button type="button" className="iv-day-button" data-day={cell.key} tabIndex={isSelected ? 0 : -1} aria-label={dayLabel(cell.date, dayItems.length, cell.isToday)} aria-current={cell.isToday ? "date" : undefined} onClick={() => choose(cell.key)}>
                        <span className="iv-day-number" aria-hidden="true">
                          {cell.day}
                        </span>
                        {phone ? (
                          dayItems.length > 0 && (
                            <span className="iv-day-dots" aria-hidden="true">
                              {dayItems.slice(0, 3).map((item) => (
                                <span key={item.key} className={`iv-dot${item.state === "cancelled" ? " is-cancelled" : ""}`} />
                              ))}
                            </span>
                          )
                        ) : (
                          <span className="iv-day-items" aria-hidden="true">
                            {dayItems.slice(0, SHOWN_PER_DAY).map((item) => (
                              <span key={item.key} className={`iv-chip${item.state === "cancelled" ? " is-cancelled" : ""}${item.state === "completed" ? " is-completed" : ""}`}>
                                {chipText(item)}
                              </span>
                            ))}
                            {extra > 0 && <span className="iv-chip-more">+{extra} more</span>}
                          </span>
                        )}
                      </button>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
        <p className="iv-calendar-hint">
          Use the arrow keys to move between days. {undated > 0 && `${countLabel(undated, "interview")} without a usable date ${undated === 1 ? "is" : "are"} only in the List view.`}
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
