export function accountErrorMessage(error) {
  if(['auth/invalid-credential','auth/invalid-login-credentials','auth/wrong-password','auth/user-not-found'].includes(error?.code))return 'Email or password is incorrect. Use the exact email address from your latest password-reset email and the new password.';
  if(error?.code==='auth/user-disabled')return 'This account is disabled. Contact support.';
  if(['auth/expired-action-code','auth/invalid-action-code'].includes(error?.code))return 'This link is invalid, expired or already used. Request a new email.';
  if(['auth/user-token-expired','auth/requires-recent-login'].includes(error?.code))return 'Please sign in again before continuing.';
  if(error?.code==='auth/network-request-failed')return 'Connection unavailable. Please try again.';
  if(error?.code==='auth/password-does-not-meet-requirements')return 'This password does not meet the account password policy. Choose a stronger password.';
  if(error?.code==='auth/popup-closed-by-user'||error?.code==='auth/cancelled-popup-request')return 'Sign-in was cancelled. You can try again.';
  if(error?.code==='auth/popup-blocked')return 'Your browser blocked the sign-in window. Allow popups for this site and try again.';
  if(error?.code==='auth/operation-not-allowed'||error?.code==='auth/unauthorized-domain')return 'This sign-in option needs to be enabled for this website. You can still use email and password.';
  if(error?.code==='auth/account-exists-with-different-credential')return 'This email uses another sign-in method. Use the original method; accounts have not been merged.';
  if(error?.code==='auth/email-already-in-use' || error?.code==='auth/credential-already-in-use') return 'This account already exists. Sign in, then build a new trip under that account.';
  if(error?.code==='auth/weak-password') return 'Choose a password with at least 8 characters.';
  if(error?.code==='auth/invalid-email') return 'Enter a valid email address.';
  if(error?.code==='auth/too-many-requests') return 'Too many attempts. Please wait before trying again.';
  return 'The account request could not be completed. Check your details and connection, then try again.';
}
