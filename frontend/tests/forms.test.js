import assert from 'node:assert/strict';
import { test } from 'node:test';
import { maskBranch, maskTaxId } from '../src/lib/masks.js';
import { passwordIsStrong } from '../src/lib/password.js';

test('máscara de CPF e CNPJ', () => {
  assert.equal(maskTaxId('12345678901'), '123.456.789-01');
  assert.equal(maskTaxId('12345678000190'), '12.345.678/0001-90');
  assert.equal(maskTaxId('12.345.678/0001-90999'), '12.345.678/0001-90');
});

test('máscara de agência com dígito', () => {
  assert.equal(maskBranch('01234'), '0123-4');
  assert.equal(maskBranch('012'), '012');
});

test('regra de senha espelha a do servidor', () => {
  assert.equal(passwordIsStrong('Cavalo-Bateria-42'), true);
  assert.equal(passwordIsStrong('senhafracademais'), false);
  assert.equal(passwordIsStrong('Curta-1'), false);
  assert.equal(passwordIsStrong('Mariana-Bateria-42', { fullName: 'Mariana Souza' }), false);
});
