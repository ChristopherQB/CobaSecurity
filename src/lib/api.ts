import { getAuth } from 'firebase/auth';
import type { Attendance } from '@/lib/types';
import { LAN_MODE, LOCAL_AUTH } from '@/lib/auth-mode';

/** Firebase solamente valida la identidad Google; NINGÚN dato escolar se lee de Firestore. */
export const DATA_API_BASE = LAN_MODE ? '' : (process.env.NEXT_PUBLIC_DATA_API_URL || 'http://127.0.0.1:5050').replace(/\/+$/, '');
const MANUAL_ATTENDANCE_API_BASE = process.env.NEXT_PUBLIC_MANUAL_ATTENDANCE_API_URL?.trim().replace(/\/+$/, '');
export const MANUAL_ATTENDANCE_ENABLED = LAN_MODE ? process.env.NEXT_PUBLIC_LAN_JAVA === '1' : Boolean(MANUAL_ATTENDANCE_API_BASE);
const KIOSK_API_BASE = LAN_MODE ? '/kiosk' : (process.env.NEXT_PUBLIC_KIOSK_URL || 'http://127.0.0.1:5000').replace(/\/+$/, '');
export const KIOSK_SOCKET_URL = LAN_MODE ? undefined : KIOSK_API_BASE;
export const KIOSK_SOCKET_PATH = LAN_MODE ? '/kiosk/socket.io' : '/socket.io';

export function dataApi<T = any>(route: string, options: RequestInit = {}): Promise<T> {
  return requestApi<T>(DATA_API_BASE, route, options);
}

export function manualAttendanceApi(route: string, options: RequestInit): Promise<unknown> {
  if (!MANUAL_ATTENDANCE_ENABLED) throw new Error('El servicio Java de asistencia no está configurado.');
  return requestApi(LAN_MODE ? '' : MANUAL_ATTENDANCE_API_BASE!, `manual-attendance${route}`, options);
}

export function kioskApi<T = any>(route: string, options: RequestInit = {}): Promise<T> {
  return requestApi<T>(KIOSK_API_BASE, route, options);
}

export async function firebaseToken(): Promise<string> {
  const user = getAuth().currentUser;
  if (!user) throw new Error('Inicia sesión con Google para continuar.');
  return user.getIdToken();
}

async function requestApi<T>(base: string, route: string, options: RequestInit): Promise<T> {
  const headers = new Headers(options.headers);
  if (!LOCAL_AUTH) headers.set('Authorization', `Bearer ${await firebaseToken()}`);
  if (options.body && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
  const response = await fetch(`${base}/api/${route.replace(/^\/+/, '')}`, {
    ...options,
    headers,
    credentials: LOCAL_AUTH ? 'include' : options.credentials,
    cache: 'no-store',
  });
  let result: any = {};
  try { result = await response.json(); } catch { /* Mostrar HTTP si falla el servidor. */ }
  if (!response.ok || result.success === false) {
    throw new Error(result.error || `Error del servidor PostgreSQL (HTTP ${response.status})`);
  }
  return result as T;
}

export function toAttendance(item: any): Attendance {
  return { ...item, timestamp: item.timestamp ? new Date(item.timestamp) : new Date(0),
    voidedAt: item.voidedAt ? new Date(item.voidedAt) : null } as Attendance;
}
