import test from 'node:test';
import assert from 'node:assert/strict';
import { headerModesToApply, headerQuestion } from '../../frontend/js/header_choice.js';

const csv = (names, warnings = []) => ({ filename: 'vendas.csv', analysis: {
  file_type: 'csv', warnings, tables: [{ column_analyses: names.map(name => ({ name })) }] } });
const ambiguousWarning = "A presença de cabeçalho em 'Dados' é ambígua; a primeira linha foi tratada como dados.";

test('a CSV with a confidently detected header is still confirmed, listing its columns', () => {
  const question = headerQuestion(csv(['id', 'nome', 'valor']));
  assert.deepEqual(question, { filename: 'vendas.csv', ambiguous: false, applied: 'true',
    columns: ['id', 'nome', 'valor'], moreColumns: 0 });
});

test('an ambiguous CSV is confirmed without listing first-row values', () => {
  const question = headerQuestion(csv(['0', '1'], [ambiguousWarning]));
  assert.equal(question.ambiguous, true);
  assert.equal(question.applied, 'false');
  assert.deepEqual(question.columns, []);
});

test('long headers are listed up to eight columns', () => {
  const question = headerQuestion(csv(Array.from({ length: 11 }, (_, i) => `c${i}`)));
  assert.equal(question.columns.length, 8);
  assert.equal(question.moreColumns, 3);
});

test('XLSX files and failed files are not asked', () => {
  assert.equal(headerQuestion({ filename: 'a.xlsx', analysis: { file_type: 'xlsx', warnings: [] } }), null);
  assert.equal(headerQuestion({ filename: 'b.csv', analysis: null, error: 'x' }), null);
});

test('confirming what was applied needs no new analysis', () => {
  const questions = [headerQuestion(csv(['id'])), headerQuestion(csv(['0'], [ambiguousWarning]))];
  assert.equal(headerModesToApply(questions, ['true', 'false']), null);
  assert.equal(headerModesToApply(questions, [null, null]), null);
});

test('only changed answers are sent; other files stay on automatic detection', () => {
  const questions = [headerQuestion(csv(['id'])), null, headerQuestion(csv(['0'], [ambiguousWarning]))];
  assert.deepEqual(headerModesToApply(questions, ['false', null, 'true']), ['false', 'auto', 'true']);
  assert.deepEqual(headerModesToApply(questions, ['true', null, 'true']), ['auto', 'auto', 'true']);
});
