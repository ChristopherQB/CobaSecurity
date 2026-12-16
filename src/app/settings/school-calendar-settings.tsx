'use client';

import { useEffect, useState } from 'react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { useToast } from '@/hooks/use-toast';
import { dataApi } from '@/lib/api';
import { DEFAULT_SCHOOL_ZONE, schoolDay, type SchoolCalendar } from '@/lib/attendance-report';

export function SchoolCalendarSettings() {
  const { toast } = useToast();
  const [month, setMonth] = useState(() => schoolDay(new Date(), DEFAULT_SCHOOL_ZONE).slice(0, 7));
  const [days, setDays] = useState('');
  const [loadedMonth, setLoadedMonth] = useState('');
  const [saving, setSaving] = useState(false);
  const [configured, setConfigured] = useState(false);

  useEffect(() => {
    if (!month) return;
    let active = true;
    setLoadedMonth('');
    void dataApi<SchoolCalendar>(`school-calendar?month=${encodeURIComponent(month)}`).then(result => {
      if (!active) return;
      setConfigured(result.days !== null);
      setDays(result.days?.join('\n') ?? '');
      setLoadedMonth(month);
    }).catch(() => { if (active) toast({ variant: 'destructive', title: 'No se pudo consultar el calendario' }); });
    return () => { active = false; };
  }, [month, toast]);

  async function save() {
    setSaving(true);
    try {
      const dates = days.split(/[\s,]+/).filter(Boolean);
      const result = await dataApi<SchoolCalendar>(`school-calendar?month=${encodeURIComponent(month)}`, {
        method: 'PUT', body: JSON.stringify({ days: dates }),
      });
      setDays(result.days?.join('\n') ?? '');
      setConfigured(true);
      toast({ title: 'Calendario escolar guardado' });
    } catch (error) {
      toast({ variant: 'destructive', title: 'Calendario sin guardar', description: error instanceof Error ? error.message : undefined });
    } finally { setSaving(false); }
  }

  return <Card><CardHeader><CardTitle>Días lectivos</CardTitle></CardHeader><CardContent className="space-y-4">
    <div><Label htmlFor="school-month">Mes</Label><Input id="school-month" type="month" value={month} disabled={saving} onChange={event => setMonth(event.target.value)} /></div>
    <div><Label htmlFor="school-days">Fechas con clases</Label><Textarea id="school-days" value={days} rows={5}
      disabled={loadedMonth !== month || saving} onChange={event => setDays(event.target.value)} />
    <p className="text-sm text-muted-foreground">Escribe una fecha AAAA-MM-DD por línea. Guarda la lista vacía si ese mes no tiene clases.</p></div>
    {loadedMonth === month && !configured && <p className="text-sm text-muted-foreground">Este mes aún no tiene calendario guardado.</p>}
    <Button disabled={!month || loadedMonth !== month || saving} onClick={() => void save()}>Guardar días lectivos</Button>
  </CardContent></Card>;
}
