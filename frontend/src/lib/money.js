// Formatação de dinheiro sem passar por float: o servidor envia texto decimal ("1500.00")
// e aqui só reorganizamos os dígitos para o padrão brasileiro ("R$ 1.500,00").

export function isNegative(value) {
  return String(value ?? '').trim().startsWith('-');
}

export function formatMoney(value, { signed = false, inflow = true } = {}) {
  const text = String(value ?? '0').trim() || '0';
  const negative = isNegative(text);
  const [integerPart, fractionPart = ''] = text.replace(/^[-+]/, '').split('.');
  const digits = integerPart.replace(/\D/g, '').replace(/^0+(?=\d)/, '') || '0';
  const grouped = digits.replace(/\B(?=(\d{3})+(?!\d))/g, '.');
  const cents = `${fractionPart.replace(/\D/g, '')}00`.slice(0, 2);
  const amount = `R$ ${grouped},${cents}`;
  if (signed) return `${inflow ? '+' : '−'} ${amount}`;
  return negative ? `−${amount}` : amount;
}
