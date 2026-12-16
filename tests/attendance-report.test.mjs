import { strict as assert } from 'node:assert';
import { test } from 'node:test';
import { attendanceSummary, movementDay, schoolDay, schoolTime } from '../src/lib/attendance-report.ts';

const timezone = 'America/Merida';
const calendar = { month: '2026-12', days: ['2026-12-14', '2026-12-15', '2026-12-16', '2026-12-18'],
  today: '2026-12-16', timezone, entryTime: '07:00', lateGraceMinutes: 10 };
const row = (timestamp, extra = {}) => ({ timestamp: new Date(timestamp), type: 'entrada', ...extra });

test('usa el día persistido o la fecha del plantel cerca de medianoche', () => {
  const record = row('2026-12-16T06:15:00Z');
  assert.equal(schoolDay(record.timestamp, 'America/Tijuana'), '2026-12-15');
  assert.equal(movementDay(record, timezone), '2026-12-16');
  assert.equal(movementDay({ ...record, localDate: '2026-12-16' }, 'America/Tijuana'), '2026-12-16');
  assert.equal(schoolTime(record.timestamp, timezone), '00:15');
});

test('cuenta un día lectivo sin captura, descarta anulados y usa la primera entrada', () => {
  const records = [
    row('2026-12-14T13:10:00Z'), row('2026-12-14T13:45:00Z'),
    row('2026-12-15T13:11:00Z'), row('2026-12-15T13:00:00Z', { voided: true }),
    row('2026-12-16T20:00:00Z', { type: 'salida' }), row('2026-12-18T13:00:00Z'),
  ];
  const summary = attendanceSummary(records, calendar);
  assert.deepEqual(summary, { presentDays: 2, lateDays: 1, scheduledDays: 3, absences: 1, percentage: 200 / 3 });
});

test('distingue un mes sin configurar de un calendario explícitamente vacío', () => {
  const records = [row('2026-12-14T13:10:00Z')];
  assert.deepEqual(attendanceSummary(records, { ...calendar, days: null }),
    { presentDays: 1, lateDays: 0, scheduledDays: null, absences: null, percentage: null });
  assert.deepEqual(attendanceSummary(records, { ...calendar, days: [] }),
    { presentDays: 0, lateDays: 0, scheduledDays: 0, absences: 0, percentage: null });
});
