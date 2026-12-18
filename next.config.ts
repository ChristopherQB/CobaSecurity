import type { NextConfig } from 'next';

const profile = process.env.ZENKAY_OFFLINE_PROFILE;
const offline = profile === 'java' || profile === 'flask';
const policy = [
  "script-src 'self' 'unsafe-inline'",
  "connect-src 'self' http://127.0.0.1:5050 http://127.0.0.1:5051 http://127.0.0.1:5000 ws://127.0.0.1:5000",
  "img-src 'self' data: blob:",
  "font-src 'self' data:",
  "style-src 'self' 'unsafe-inline'",
  "object-src 'none'",
  "frame-src 'none'",
  "frame-ancestors 'none'",
  "base-uri 'self'",
  "form-action 'self'",
].join('; ');

const config: NextConfig = offline ? {
  distDir: `.next-offline-${profile}`,
  env: { NEXT_PUBLIC_OFFLINE_MODE: '1' },
  async headers() {
    return [{
      source: '/:path*',
      headers: [
        { key: 'Content-Security-Policy', value: policy },
        { key: 'Referrer-Policy', value: 'no-referrer' },
      ],
    }];
  },
} : {};

export default config;
