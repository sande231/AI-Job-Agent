// Phase 4C: how the salaries of one job's sources differ, in plain words.
// Every source's salary is shown as that source states it; the page
// never converts an amount, guesses a currency or picks one source.

export const SALARY_CONFLICT_TEXT = Object.freeze({
  periods_differ:
    "The sources state the salary for different periods (for example per hour and per year). Each is shown as stated; nothing is converted.",
  currencies_differ: "The sources state the salary in different currencies. Each is shown as stated; nothing is converted.",
  amounts_differ: "The sources state different salary amounts. Each is shown as its source states it.",
  terms_not_stated_by_every_source:
    "The sources state the same amounts, but not every source states the currency or the period. Nothing is assumed for the others.",
});
