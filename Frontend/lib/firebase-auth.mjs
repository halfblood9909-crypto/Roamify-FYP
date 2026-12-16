import { initializeApp, getApps } from 'firebase/app';
import { getAuth, connectAuthEmulator, setPersistence, browserSessionPersistence, browserLocalPersistence,
  onIdTokenChanged, signInAnonymously, signInWithEmailAndPassword, createUserWithEmailAndPassword,
  linkWithCredential, EmailAuthProvider, signOut, GoogleAuthProvider, OAuthProvider, signInWithPopup, linkWithPopup,
  sendEmailVerification, sendPasswordResetEmail, reload, checkActionCode, applyActionCode,
  verifyPasswordResetCode, confirmPasswordReset } from 'firebase/auth';

export async function connectAccounts(config) {
  const name=`roamify-${config.web_config.projectId}`;
  const app=getApps().find(app=>app.name===name)||initializeApp(config.web_config,name);
  const auth=getAuth(app);
  if(config.mode==='local') {
    if(!['localhost','127.0.0.1'].includes(window.location.hostname)) throw new Error('Local accounts require localhost.');
    if(!auth.emulatorConfig) connectAuthEmulator(auth,config.emulator_url,{disableWarnings:true});
  }
  // Real accounts stay signed in across tabs in this browser until sign-out.
  // Keep local emulator tests isolated to their browser session.
  await setPersistence(auth,config.mode==='cloud'?browserLocalPersistence:browserSessionPersistence);
  return {
    observe:callback=>onIdTokenChanged(auth,user=>callback(user ? {uid:user.uid,email:user.email,isAnonymous:user.isAnonymous,
      emailVerified:user.emailVerified,providers:user.providerData.map(p=>p.providerId)}:null)),
    sendVerification:async()=>{
      const user=auth.currentUser;
      if(!user||user.isAnonymous)throw {code:'auth/user-token-expired'};
      if(!user.emailVerified)await sendEmailVerification(user,{url:window.location.origin+'/login'});
    },
    refreshVerification:async()=>{
      const user=auth.currentUser;if(!user||user.isAnonymous)throw {code:'auth/user-token-expired'};
      await reload(user);if(auth.currentUser?.uid!==user.uid)throw {code:'auth/user-token-expired'};
      await user.getIdToken(true);return user.emailVerified;
    },
    resetEmail:async email=>{
      try{await sendPasswordResetEmail(auth,email,{url:window.location.origin+'/login'});}
      catch(e){if(!['auth/user-not-found','auth/invalid-credential'].includes(e.code))throw e;}
    },
    inspectAction:async(mode,code)=>{
      if(mode==='resetPassword'){await verifyPasswordResetCode(auth,code);return;}
      if(mode==='verifyEmail'){
        const action=await checkActionCode(auth,code);
        if(action.operation!=='VERIFY_EMAIL')throw {code:'auth/invalid-action-code'};
        return;
      }
      throw {code:'auth/invalid-action-code'};
    },
    verifyEmailCode:async code=>{
      const action=await checkActionCode(auth,code);
      if(action.operation!=='VERIFY_EMAIL')throw {code:'auth/invalid-action-code'};
      await applyActionCode(auth,code);
      if(auth.currentUser){await reload(auth.currentUser);await auth.currentUser.getIdToken(true);}
    },
    confirmReset:async(code,password)=>{await confirmPasswordReset(auth,code,password);if(auth.currentUser)await signOut(auth);},
    guest:()=>signInAnonymously(auth),
    login:(email,password)=>signInWithEmailAndPassword(auth,email,password),
    register:async(email,password)=>{
      const user=auth.currentUser;
      const result=user?.isAnonymous ? await linkWithCredential(user,EmailAuthProvider.credential(email,password))
        : await createUserWithEmailAndPassword(auth,email,password);
      await result.user.getIdToken(true);
    },
    social:async(name,mode)=>{
      if(!['google','apple'].includes(name)||!config.social_providers?.[name])throw {code:'auth/operation-not-allowed'};
      const provider=name==='google'?new GoogleAuthProvider():new OAuthProvider('apple.com');
      if(name==='google')provider.setCustomParameters({prompt:'select_account'});
      else provider.addScope('email');
      const user=auth.currentUser;
      // Registration can upgrade the current anonymous UID. Existing-account
      // conflicts require an explicit sign-in; never merge accounts by email.
      const result=mode==='register'&&user?.isAnonymous?await linkWithPopup(user,provider):await signInWithPopup(auth,provider);
      await result.user.getIdToken(true);
    },
    logout:()=>signOut(auth),
    token:async expectedUid=>{
      const user=auth.currentUser;
      if(!user || (expectedUid && user.uid!==expectedUid)) throw new Error('Your account changed. Please retry.');
      const token=await user.getIdToken();
      if(auth.currentUser?.uid!==user.uid) throw new Error('Your account changed. Please retry.');
      return token;
    },
  };
}
