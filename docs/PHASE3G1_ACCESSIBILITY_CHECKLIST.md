# Accessibility and responsive checklist (Phase 3G.1)

What was checked automatically, and what still needs a person. The
automated checks ran in headless Chrome against the production build with
synthetic data (`~/AI-Job-Agent-review/phase3g1-screenshots-*/`). **No real
phone, tablet or screen reader was used, and no second browser engine**:
Safari's automation needs a setting ("Allow remote automation") that was
not changed, and Firefox is not installed.

## Checked automatically (every screenshot)

- [x] No horizontal overflow (page width <= window width).
- [x] Every button, link and tab has an accessible name.
- [x] Every form field has a label.
- [x] No duplicate ids.
- [x] Text contrast at least 4.5:1 (3:1 for large text), computed from the
      rendered colours.

## Checked automatically (responsive sweep)

Discover with a job open at 1920, 1440, 1280, 1024, 768, 430, 390, 375 and
320 px, plus 200% zoom (1440 x 900 at 2x = 720 x 450 CSS px):

- [x] No horizontal overflow at any width or at 200% zoom.
- [x] Controls at least 24 x 24 px (WCAG 2.5.8). A text field counts with
      its label, which is the click target. Text-style buttons measured
      23.6 px tall (and "Edit" 23.7 px wide) before Phase 3G.1 and now have
      a 24 x 24 px minimum; the sweep finds none under 24 px at any width.
- [x] 320 px: the job's section buttons are at least 44 px tall; the sticky
      actions are a named region ("Job actions"); the page title is the
      short form and not cut off.
- [x] Keyboard: arrow keys move between the Discover tabs; the focused tab
      is selected, scrolled into view and has a visible focus style.
- [x] Escape closes the summary and practice-question confirmation dialogs
      and sends nothing (the other dialogs were confirmed with
      a button in this run).

## For a person to check (not done)

Keyboard only (no mouse), desktop:
- [ ] Tab through Discover, a job's details, the AI confirmation dialog,
      the preparation workspace and Profile > Resume understanding. Focus is
      always visible and moves in reading order.
- [ ] In a dialog, Tab stays inside it; Escape closes it and focus returns
      to the button that opened it.
- [ ] "Leave this skill out of matching", "Ignore in matching" and their undo
      buttons work with Enter and Space.

Screen reader (VoiceOver on macOS: Cmd+F5; on iPhone: Settings >
Accessibility > VoiceOver):
- [ ] A job row reads its title, company, label and "Experience needs
      confirmation" when shown.
- [ ] The confirmation dialog is announced as a dialog with its title; the
      "Taken out before sending" line is read.
- [ ] The material state chips (Saved, Affected by privacy changes) and the
      insight labels (AI suggestion, Posting requirement) are read with
      their text.
- [ ] The trends table is read as a table with its column headers.
- [ ] Loading and error messages (AI failed, timed out) are announced.

Real devices:
- [ ] iPhone in Safari, portrait and landscape: bottom navigation, sticky
      job actions and dialogs do not hide content; nothing needs sideways
      scrolling.
- [ ] An Android phone in Chrome: the same.
- [ ] A tablet at about 768-1024 px: the menu button opens and closes the
      navigation.

Settings:
- [ ] Browser zoom 200% and text-only zoom 200% (Safari: View > Make Text
      Bigger): nothing is cut off or overlaps.
- [ ] macOS "Reduce motion" on: no essential information depends on
      animation.
- [ ] "Increase contrast" on: borders and focus rings stay visible.

Other browsers:
- [ ] Safari and Firefox on the desktop: one pass through Discover, a job's
      details and a confirmation dialog.
