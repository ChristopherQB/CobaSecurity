'use client';
import { useState } from 'react';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogFooter } from '@/components/ui/dialog';
import { Fingerprint } from 'lucide-react';
import type { Student } from '@/lib/types';
import { useToast } from '@/hooks/use-toast';
import { kioskApi } from '@/lib/api';
import { SCHOOL_ID } from '@/lib/school';
export function EnrollFingerprintDialog({ student, onClose }: {student: Student; onClose: ()=>void}) {
 const [waiting,setWaiting]=useState(false);
 const [status,setStatus]=useState('');
 const [acknowledged,setAcknowledged]=useState(false);
 const { toast }=useToast();
 const enroll=async()=>{
   if (!acknowledged || waiting) return;
   setWaiting(true); setStatus('Coloca el mismo dedo cuatro veces y retíralo completamente entre capturas (máximo 90 segundos)…');
   try {
     const result=await kioskApi<{ warning?: string }>('enroll', {
       method:'POST',
       body:JSON.stringify({studentId:student.id,schoolId:SCHOOL_ID})
     });
     toast({title:'Huella guardada',description:result.warning || 'Cuatro capturas completadas. Se guardó una plantilla y se actualizó el lector.'});
     onClose();
   } catch(e:any){toast({variant:'destructive',title:'Error biométrico',description:e.message});}
   finally {setWaiting(false);setStatus('');}
 };
 return <Dialog open onOpenChange={(open)=>{if(!open&&!waiting)onClose();}}><DialogContent>
   <DialogHeader><DialogTitle className="flex items-center gap-2"><Fingerprint/>{student.enrollmentStatus === 'done'?'Reemplazar huella':'Registrar huella'}</DialogTitle>
   <DialogDescription>{student.nombre || student.matricula || student.id}. El servidor biométrico debe estar funcionando en esta misma computadora. Tres capturas crean una plantilla y la cuarta comprueba que coincide.</DialogDescription></DialogHeader>
   <p className="text-sm">El sistema guarda una plantilla biométrica cifrada en PostgreSQL. Usa asistencia manual si la captura biométrica no está autorizada.</p>
   <label className="flex items-start gap-2 text-sm">
     <input type="checkbox" className="mt-1" checked={acknowledged} disabled={waiting} onChange={event => setAcknowledged(event.target.checked)} />
     Confirmo que seguí el procedimiento del plantel para informar a la familia y verificar la autorización aplicable.
   </label>
   {waiting&&<p className="text-sm">{status}</p>}
   <DialogFooter><Button variant="outline" onClick={onClose} disabled={waiting}>Cancelar</Button><Button disabled={waiting || !acknowledged} onClick={enroll}>{waiting?'Registrando…':student.enrollmentStatus === 'done'?'Reemplazar huella':'Iniciar registro'}</Button></DialogFooter>
 </DialogContent></Dialog>;
}
