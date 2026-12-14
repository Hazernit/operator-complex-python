export const formatNumber = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 2 }).format;

export function formatDuration(seconds: number): string {
  return `${formatNumber(seconds)} с`;
}
