import './globals.css';
import { themeBootstrap } from '../lib/theme.mjs';
import { TripProvider } from '../components/trip-provider';
import AuthProvider from '../components/auth-provider';
import { AccountNav } from '../components/account-pages';
import RuntimeGate from '../components/runtime-gate';
export const metadata = { title: 'Roamify | A little further, a little freer', description: 'Plan your next Pakistan getaway with a transparent travel budget.' };
export default function RootLayout({ children }) {
  return <html lang="en" suppressHydrationWarning><head><script dangerouslySetInnerHTML={{ __html: themeBootstrap }} /></head><body><RuntimeGate route={children}><AuthProvider><TripProvider persist><AccountNav />{children}</TripProvider></AuthProvider></RuntimeGate></body></html>;
}
