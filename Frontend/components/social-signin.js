'use client';

export default function SocialSignIn({auth, mode, busy, onSignIn}) {
 const providers = auth.socialProviders;
 if (!providers?.google) return null;

 return <div className="social-signin">
  <div className="social-signin-buttons">
   <button type="button" className="social-button google" disabled={busy} onClick={()=>onSignIn('google')}>
    <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24"><path fill="#4285F4" d="M21.6 12.23c0-.71-.06-1.39-.18-2.05H12v3.88h5.38a4.6 4.6 0 0 1-2 3.01v2.5h3.24c1.9-1.75 2.98-4.33 2.98-7.34Z"/><path fill="#34A853" d="M12 22c2.7 0 4.96-.9 6.62-2.43l-3.24-2.5c-.9.6-2.04.97-3.38.97-2.6 0-4.81-1.76-5.6-4.12H3.05v2.58A10 10 0 0 0 12 22Z"/><path fill="#FBBC05" d="M6.4 13.92a6 6 0 0 1 0-3.84V7.5H3.05a10 10 0 0 0 0 9l3.35-2.58Z"/><path fill="#EA4335" d="M12 5.96c1.47 0 2.79.51 3.83 1.51l2.87-2.87A9.6 9.6 0 0 0 12 2a10 10 0 0 0-8.95 5.5l3.35 2.58C7.19 7.72 9.4 5.96 12 5.96Z"/></svg>
    <span>{mode==='register' ? 'Sign up' : 'Sign in'} with Google</span>
   </button>
  </div>
  {providers.demo && <p className="small social-notice">This local demo uses simulated Google sign-in.</p>}
  <div className="auth-divider"><span>or continue with email</span></div>
 </div>;
}
