'use client';
import * as React from 'react';
import type { Student, Attendance } from '@/lib/types';
import { PageHeader } from '@/components/page-header';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { format, addMonths, subMonths } from 'date-fns';
import { es } from 'date-fns/locale';
import { ChevronLeft, ChevronRight, Download } from 'lucide-react';
import { useToast } from '@/hooks/use-toast';
import { useTodayAttendance } from '@/components/data/today-attendance-provider';
import { dataApi } from '@/lib/api';
import { attendanceSummary, calendarDate, groupDailyMovements, movementDay, schoolTime, type SchoolCalendar } from '@/lib/attendance-report';

interface StudentReportCardProps {
    student: Student;
    attendance: Attendance[];
    onBack: () => void;
}

export function StudentReportCard({ student, attendance, onBack }: StudentReportCardProps) {
    const { day, timezone } = useTodayAttendance();
    const [currentMonth, setCurrentMonth] = React.useState(day);
    const { toast } = useToast();
    const monthKey = format(currentMonth, 'yyyy-MM');
    const [calendar, setCalendar] = React.useState<SchoolCalendar | null>(null);
    const [exporting, setExporting] = React.useState(false);
    const recordsFor = (month: string) => attendance.filter(record =>
        record.studentId === student.id && movementDay(record, timezone).startsWith(month + '-')
    );

    React.useEffect(() => {
        let active = true;
        void dataApi<SchoolCalendar>(`school-calendar?month=${monthKey}`).then(result => {
            if (active) setCalendar(result);
        }).catch(() => { if (active) setCalendar(null); });
        return () => { active = false; };
    }, [monthKey, day]);

    const monthly = recordsFor(monthKey);
    const summary = calendar?.month === monthKey ? attendanceSummary(monthly, calendar) : null;
    const attendanceByDay = [...groupDailyMovements(monthly, timezone)]
        .sort(([a], [b]) => b.localeCompare(a))
        .map(([key, times]) => ({ date: calendarDate(key), ...times }));

    const handleExport = async () => {
        setExporting(true);
        try {
            const XLSX = await import('xlsx');
            const months = new Set(attendance.filter(record => record.studentId === student.id)
                .map(record => movementDay(record, timezone).slice(0, 7)));
            months.add(monthKey);
            const wb = XLSX.utils.book_new();
            for (const month of [...months].sort().reverse()) {
                const config = await dataApi<SchoolCalendar>(`school-calendar?month=${month}`);
                const records = recordsFor(month);
                const metrics = attendanceSummary(records, config);
                const date = calendarDate(month + '-01');
                const rows = [
                    { Campo: 'Alumno', Valor: student.nombre },
                    { Campo: 'Grupo', Valor: student.grupo },
                    { Campo: 'Comunidad', Valor: student.comunidad },
                    { Campo: 'Mes', Valor: format(date, 'MMMM yyyy', { locale: es }) },
                    { Campo: 'Días lectivos', Valor: metrics.scheduledDays ?? 'Sin calendario' },
                    { Campo: 'Días asistidos', Valor: metrics.presentDays },
                    { Campo: 'Ausencias', Valor: metrics.absences ?? 'Sin calendario' },
                    { Campo: '% de asistencia', Valor: metrics.percentage === null ? 'No calculable' : metrics.percentage.toFixed(1) + '%' },
                    { Campo: 'Retardos', Valor: metrics.lateDays },
                ];
                const ws = XLSX.utils.json_to_sheet(rows, { skipHeader: true });
                ws['!cols'] = [{ wch: 25 }, { wch: 30 }, { wch: 18 }];
                XLSX.utils.sheet_add_json(ws, [{}], { origin: -1 });
                XLSX.utils.sheet_add_json(ws, [...groupDailyMovements(records, config.timezone)]
                    .sort(([a], [b]) => a.localeCompare(b))
                    .map(([key, times]) => ({
                        Fecha: key,
                        Entrada: times.entrada ? schoolTime(times.entrada, config.timezone) : 'Sin registro',
                        Salida: times.salida ? schoolTime(times.salida, config.timezone) : 'Sin registro',
                    })), { origin: -1 });
                XLSX.utils.book_append_sheet(wb, ws, month);
            }
            XLSX.writeFile(wb, `reporte_completo_${student.matricula || student.id}_${format(day, 'yyyy-MM-dd')}.xlsx`);
            toast({ title: 'Reporte completo generado' });
        } catch (error) {
            toast({ variant: 'destructive', title: 'No se pudo exportar el reporte', description: error instanceof Error ? error.message : undefined });
        } finally { setExporting(false); }
    };

    return (
        <div className="container mx-auto py-2">
            <PageHeader title={`Reporte de ${student.nombre}`} description={`Grupo: ${student.grupo} | Matrícula: ${student.matricula || student.id} | Comunidad: ${student.comunidad}`}>
                <div className="flex gap-2 items-center">
                    <Button onClick={handleExport} disabled={exporting}>
                        <Download className="mr-2 h-4 w-4" />
                        Exportar Reporte Completo
                    </Button>
                    <Button variant="outline" onClick={onBack}>
                        <ChevronLeft className="mr-2 h-4 w-4" />
                        Nueva Búsqueda
                    </Button>
                </div>
            </PageHeader>
             <Card>
                <CardHeader className="flex flex-row items-center justify-between">
                    <div className="flex gap-2 items-center">
                      <Button variant="outline" size="icon" onClick={() => setCurrentMonth(subMonths(currentMonth, 1))}>
                          <ChevronLeft className="h-4 w-4" />
                      </Button>
                      <CardTitle className="capitalize text-xl">
                          {format(currentMonth, 'MMMM yyyy', { locale: es })}
                      </CardTitle>
                      <Button variant="outline" size="icon" onClick={() => setCurrentMonth(addMonths(currentMonth, 1))}>
                          <ChevronRight className="h-4 w-4" />
                      </Button>
                    </div>
                </CardHeader>
                <CardContent>
                    <p className="mb-4 text-sm text-muted-foreground">{summary ? (summary.scheduledDays === null ? `Sin calendario. Días con entrada: ${summary.presentDays}. Retardos: ${summary.lateDays}.` : `Días lectivos: ${summary.scheduledDays} · Asistencias: ${summary.presentDays} · Ausencias: ${summary.absences} · Retardos: ${summary.lateDays}`) : "Calendario no disponible para este mes."}</p>
                     {attendanceByDay.length > 0 ? (
                        <div className="space-y-3">
                            <div className="grid grid-cols-3 gap-4 font-semibold text-muted-foreground p-2 text-sm">
                                <div>Fecha</div>
                                <div>Entrada</div>
                                <div>Salida</div>
                            </div>
                            {attendanceByDay.map(item => (
                                 <div key={item.date.toString()} className="grid grid-cols-3 gap-4 items-center p-3 rounded-md border text-sm">
                                    <div className="font-medium capitalize">
                                        {format(item.date, "eeee dd", { locale: es })}
                                    </div>
                                     <div className="flex items-center gap-2">
                                         {item.entrada ? (
                                             <>
                                                <span className="flex h-2 w-2 rounded-full bg-success" />
                                                <span className="font-semibold">{schoolTime(item.entrada, timezone)}</span>
                                             </>
                                         ) : (
                                             <span className="text-muted-foreground">-</span>
                                         )}
                                     </div>
                                     <div className="flex items-center gap-2">
                                         {item.salida ? (
                                              <>
                                                <span className="flex h-2 w-2 rounded-full bg-destructive" />
                                                <span className="font-semibold">{schoolTime(item.salida, timezone)}</span>
                                              </>
                                         ) : (
                                            <span className="text-muted-foreground">-</span>
                                         )}
                                     </div>
                                 </div>
                            ))}
                        </div>
                    ) : (
                        <div className="text-center text-muted-foreground py-10">
                            <p>No se encontraron registros de asistencia para este mes.</p>
                        </div>
                    )}
                </CardContent>
            </Card>
        </div>
    );
}
