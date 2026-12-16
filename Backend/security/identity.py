from functools import lru_cache
from time import time
import math
from threading import Lock
from typing import Annotated
import firebase_admin
from firebase_admin import auth, credentials
from google.auth.credentials import AnonymousCredentials
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import Field
from Backend.schemas.trip import Contract
from Backend.settings import get_settings


class Identity(Contract):
    uid: Annotated[str, Field(min_length=1, max_length=128)]
    anonymous: bool


class EmulatorCredential(credentials.Base):
    def get_credential(self):
        return AnonymousCredentials()


_app_lock=Lock()


@lru_cache(maxsize=8)
def admin_app(project, emulator):
    # Only validated explicit emulator configuration permits unsigned local tokens.
    name = 'roamify-' + project + ('-local' if emulator else '-cloud')
    with _app_lock:
        try:
            return firebase_admin.get_app(name)
        except ValueError:
            return firebase_admin.initialize_app(EmulatorCredential() if emulator else None,
                {'projectId': project, 'httpTimeout': 5}, name=name)


def verify_token(token):
    settings = get_settings()
    from Backend.product_mode import product_mode
    if product_mode()=='real' and (settings.firebase_auth_emulator_host or settings.firestore_emulator_host):
        raise HTTPException(503,detail='Production authentication is not connected.')
    if not settings.saved_trips_enabled:
        raise HTTPException(503, detail='Account saving is not configured.')
    try:
        decoded = auth.verify_id_token(token, app=admin_app(settings.firestore_project_id,
                                    settings.firebase_auth_emulator_host), check_revoked=True)
        # Emulator SDK verification intentionally differs from production.
        # Enforce these temporal/project invariants in both modes as well.
        if (type(decoded.get('exp')) not in (int,float) or not math.isfinite(decoded['exp']) or decoded['exp'] <= time()
                or type(decoded.get('iat')) not in (int,float) or not math.isfinite(decoded['iat']) or decoded['iat'] > time()+30
                or decoded.get('aud') != settings.firestore_project_id
                or decoded.get('iss') != 'https://securetoken.google.com/'+settings.firestore_project_id
                or decoded.get('sub') != decoded.get('uid')):
            raise ValueError('Invalid verified token claims.')
        provider = decoded.get('firebase', {}).get('sign_in_provider')
        if not isinstance(provider, str) or not provider:
            raise ValueError('Missing verified provider.')
        return Identity(uid=decoded['uid'], anonymous=provider == 'anonymous')
    except (auth.InvalidIdTokenError, auth.ExpiredIdTokenError, auth.RevokedIdTokenError,
            auth.UserDisabledError, auth.UserNotFoundError, ValueError, KeyError):
        raise HTTPException(401, detail='Sign in again to access your trips.', headers={'WWW-Authenticate':'Bearer'}) from None
    except Exception:
        raise HTTPException(503, detail='Identity verification is temporarily unavailable.') from None


bearer = HTTPBearer(auto_error=False)


def current_identity(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    if credentials is None or credentials.scheme.lower() != 'bearer' or len(credentials.credentials) > 8192:
        raise HTTPException(401, detail='Sign in to access your trips.', headers={'WWW-Authenticate':'Bearer'})
    return verify_token(credentials.credentials)


def signed_identity(identity: Annotated[Identity, Depends(current_identity)]):
    if identity.anonymous:
        raise HTTPException(403, detail='Create an account or sign in before saving trips.')
    return identity
