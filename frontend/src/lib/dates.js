// Datas chegam em ISO (AAAA-MM-DD); a conversão é textual para não sofrer com fuso horário.
export function formatDate(value) {
  if (!value) return '—';
  const [year, month, day] = String(value).slice(0, 10).split('-');
  return day && month && year ? `${day}/${month}/${year}` : String(value);
}
