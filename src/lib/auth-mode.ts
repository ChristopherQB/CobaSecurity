export const LOCAL_AUTH = process.env.NEXT_PUBLIC_LOCAL_AUTH === '1';
export const LAN_MODE = LOCAL_AUTH && process.env.NEXT_PUBLIC_LAN_MODE === '1';
export const OFFLINE_MODE = LOCAL_AUTH && process.env.NEXT_PUBLIC_OFFLINE_MODE === '1';
