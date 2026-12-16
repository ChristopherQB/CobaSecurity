import type { Attendance } from './types';

export type SchoolCalendar = {
  month: string;
  days: string[] | null;
  today: string;
  timezone: string;
  entryTime: string;
  lateGraceMinutes: number;
};

export const DEFAULT_SCHOOL_ZONE = 'America/Merida';

export function schoolDay(instant: Date, timezone: string): string {
  const parts = new Intl.DateTimeFormat('en-CA', { timeZone: timezone, year: 'numeric', month: '2-digit', day: '2-digit' })
    .formatToParts(instant);
  return ['year', 'month', 'day'].map(key => parts.find(part => part.type === key)?.value).join('-');
}

export function calendarDate(day: string): Date {
  return new Date(`${day}T12:00:00`);
}

export function movementDay(record: Attendance, timezone: string): string {
  return record.localDate ?? schoolDay(record.timestamp, timezone);
}

export function schoolTime(instant: Date, timezone: string, withSeconds = false): string {
  return new Intl.DateTimeFormat('es-MX', { timeZone: timezone, hourCycle: 'h23', hour: '2-digit', minute: '2-digit', ...(withSeconds ? { second: '2-digit' } : {}) }).format(instant);
}

function clockMinutes(value: string): number {
  const [hours, minutes] = value.split(':').map(Number);
  return hours * 60 + minutes;
}

export function groupDailyMovements(records: Attendance[], timezone: string) {
  const byDay = new Map<string, { entrada: Date | null; salida: Date | null }>();
  for (const record of records) {
    if (record.voided || (record.type !== 'entrada' && record.type !== 'salida')) continue;
    const day = movementDay(record, timezone);
    const times = byDay.get(day) ?? { entrada: null, salida: null };
    if (record.type === 'entrada' && (!times.entrada || record.timestamp < times.entrada)) times.entrada = record.timestamp;
    if (record.type === 'salida' && (!times.salida || record.timestamp > times.salida)) times.salida = record.timestamp;
    byDay.set(day, times);
  }
  return byDay;
}

export function attendanceSummary(records: Attendance[], calendar: SchoolCalendar) {
  const eligible = calendar.days && new Set(calendar.days.filter(day => day <= calendar.today));
  const daily = groupDailyMovements(records, calendar.timezone);
  const grace = Number.isInteger(calendar.lateGraceMinutes) ? calendar.lateGraceMinutes : 15;
  const threshold = clockMinutes(calendar.entryTime) + grace;
  let presentDays = 0;
  let lateDays = 0;
  for (const [day, times] of daily) {
    if (!times.entrada || day > calendar.today || (eligible && !eligible.has(day))) continue;
    presentDays++;
    if (clockMinutes(schoolTime(times.entrada, calendar.timezone)) > threshold) lateDays++;
  }
  const scheduledDays = eligible?.size ?? null;
  return { presentDays, lateDays, scheduledDays,
    absences: scheduledDays === null ? null : scheduledDays - presentDays,
    percentage: scheduledDays ? 100 * presentDays / scheduledDays : null };
}
