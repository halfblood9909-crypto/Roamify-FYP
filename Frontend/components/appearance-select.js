'use client';
import { useEffect, useState } from 'react';
import { applyTheme, THEME_KEY } from '../lib/theme.mjs';
export default function AppearanceSelect() {
  const [mode, setMode] = useState('system');
  useEffect(() => {
    let saved = 'system';
    try { const value = localStorage.getItem(THEME_KEY); if (['system', 'light', 'dark'].includes(value)) saved = value; } catch { /* Storage can be unavailable. */ }
    setMode(saved); applyTheme(saved);
  }, []);
  useEffect(() => {
    const query = window.matchMedia('(prefers-color-scheme: dark)');
    const sync = () => { if (mode === 'system') applyTheme('system'); };
    query.addEventListener('change', sync);
    return () => query.removeEventListener('change', sync);
  }, [mode]);
  function change(event) {
    const next = event.target.value; setMode(next); applyTheme(next);
    try { localStorage.setItem(THEME_KEY, next); } catch { /* Works for this visit. */ }
  }
  return <label className="theme-label" htmlFor="appearance">Appearance<select id="appearance" value={mode} onChange={change}><option value="system">System</option><option value="light">Light</option><option value="dark">Dark</option></select></label>;
}
