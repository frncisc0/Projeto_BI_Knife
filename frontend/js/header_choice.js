// Decides which files the user must confirm the first row for, and which header
// choice to send when the batch is analysed again.
//
// Every CSV is confirmed, even when the detection was confident: a wrong header
// silently renames every column. XLSX files are not asked: their header row is
// detected per worksheet (it may be below a title) and header_mode does not apply.

const AMBIGUOUS_WARNING = 'é ambígua';
const MAX_LISTED_COLUMNS = 8;

/** The question to ask for one batch result, or null when nothing needs confirming. */
export function headerQuestion(item) {
  const analysis = item?.analysis;
  if (!analysis || analysis.file_type !== 'csv') return null;
  const ambiguous = (analysis.warnings || []).some(warning => warning.includes(AMBIGUOUS_WARNING));
  const names = ambiguous ? [] : (analysis.tables?.[0]?.column_analyses || []).map(column => String(column.name));
  return {
    filename: item.filename,
    ambiguous,
    // How the first row was used in this analysis: as data (generic names) or as the header.
    applied: ambiguous ? 'false' : 'true',
    columns: names.slice(0, MAX_LISTED_COLUMNS),
    moreColumns: Math.max(0, names.length - MAX_LISTED_COLUMNS),
  };
}

/**
 * Header modes to send for a new analysis of the whole batch.
 * answers[i] is 'true' (header), 'false' (data) or null (keep what was applied).
 * Returns null when no answer differs from what was applied, so no new analysis is needed.
 */
export function headerModesToApply(questions, answers) {
  let changed = false;
  const modes = questions.map((question, index) => {
    const answer = answers[index];
    if (!question || answer == null || answer === question.applied) return 'auto';
    changed = true;
    return answer;
  });
  return changed ? modes : null;
}
