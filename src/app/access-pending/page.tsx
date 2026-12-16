'use client';
import { useUser } from '@/firebase';
import { Button } from '@/components/ui/button';
import { useToast } from '@/hooks/use-toast';
export default function AccessPendingPage() {
 const { user, logout } = useUser();
 const { toast } = useToast();
 return <main className="mx-auto max-w-xl py-16 space-y-5"><h1 className="text-2xl font-bold">Cuenta sin autorización</h1>
 <p>Tu cuenta {user?.email} inició sesión, pero el administrador del plantel todavía no te asignó un rol activo.</p>
 <p>Solicita al administrador que registre tu UID en la colección de usuarios del sistema. Por seguridad nadie obtiene permisos automáticamente.</p>
 <p className="text-xs break-all">UID: {user?.uid}</p><Button onClick={()=>void logout().catch(() => toast({title:'No se pudo cerrar la sesión',variant:'destructive'}))}>Cerrar sesión</Button></main>;
}
