import assert from 'node:assert/strict';
import { test } from 'node:test';
import { formatDate } from '../src/lib/dates.js';
import { formatMoney, isNegative } from '../src/lib/money.js';

test('formata texto decimal do servidor no padrão brasileiro sem usar float', () => {
  assert.equal(formatMoney('1500.00'), 'R$ 1.500,00');
  assert.equal(formatMoney('1234567.89'), 'R$ 1.234.567,89');
  assert.equal(formatMoney('0.10'), 'R$ 0,10');
  assert.equal(formatMoney('9999999999999.99'), 'R$ 9.999.999.999.999,99');
  assert.equal(formatMoney(undefined), 'R$ 0,00');
});

test('mostra sinal de saída e entrada', () => {
  assert.equal(formatMoney('-50.00'), '−R$ 50,00');
  assert.equal(formatMoney('50.00', { signed: true, inflow: true }), '+ R$ 50,00');
  assert.equal(formatMoney('50.00', { signed: true, inflow: false }), '− R$ 50,00');
  assert.equal(isNegative('-0.01'), true);
  assert.equal(isNegative('0.01'), false);
});

test('converte datas ISO sem depender de fuso horário', () => {
  assert.equal(formatDate('2026-01-31'), '31/01/2026');
  assert.equal(formatDate(null), '—');
});
