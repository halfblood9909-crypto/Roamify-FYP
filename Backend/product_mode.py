"""Real is the default. Sample workflows require an explicit operator opt-in."""
import os
from fastapi import HTTPException

def product_mode():
    value=os.getenv('ROAMIFY_PRODUCT_MODE','real').strip().lower()
    if value not in ('real','sample'):raise ValueError('Invalid ROAMIFY_PRODUCT_MODE.')
    return value

def require_sample():
    if product_mode()=='real':
        raise HTTPException(503,detail='Complete verified supplier quotes are not connected. No fictional plan or price was generated.')

def blocked_sample_path(path):
    return path in ('/api/plan','/api/destinations') or path.startswith(('/api/v2/catalog','/api/v2/results','/api/v2/saved-plans',
        '/api/v2/plan-jobs','/api/v2/demo-receipts','/api/v2/recommendations','/api/v2/assistant','/api/v2/pricing'))
