"""V1 HTTP compatibility layer; planning and arithmetic live in services."""
from contextlib import asynccontextmanager
from uuid import uuid4
import logging
import os
from fastapi import FastAPI, Request, Query
from typing import Annotated
from fastapi.exceptions import RequestValidationError, ResponseValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from Backend.catalog import catalog
from Backend.clock import today_in_pakistan  # Compatibility for existing callers.
from Backend.schemas.trip import TripRequest
from Backend.schemas.catalog import Destination
from Backend.schemas.plan import PlanV1, to_v1
from Backend.services.planning import build_plan, CatalogChoiceError
from Backend.settings import get_settings
from Backend.schemas.weather_query import WeatherQuery
from Backend.schemas.providers import Forecast
from Backend.services.weather_lookup import lookup_forecast
from Backend.api.catalog import router as catalog_router
from Backend.repositories.catalog_repository import CatalogUnavailable
from Agents.errors import PlanningOptionsError
from Backend.api.saved_trips import router as saved_router
from Backend.repositories.saved_trips import StorageUnavailable

logger = logging.getLogger('roamify.api')


@asynccontextmanager
async def lifespan(app):
    get_settings()
    catalog.snapshot()
    yield


app = FastAPI(title='Roamify API', version='0.2.0', lifespan=lifespan)
app.include_router(catalog_router)
app.include_router(saved_router)
from Backend.api.jobs import router as jobs_router
app.include_router(jobs_router)
from Backend.api.receipts import router as receipt_router
app.include_router(receipt_router)
from Backend.api.assistant import router as assistant_router
app.include_router(assistant_router)
from Backend.api.pricing import router as pricing_router
app.include_router(pricing_router)
from Backend.api.exports import router as exports_router
app.include_router(exports_router)
from Backend.api.recommendations import router as recommendations_router
app.include_router(recommendations_router)
from Backend.api.real_product import router as real_router
app.include_router(real_router)
from Backend.api.real_trips import router as real_trips_router
app.include_router(real_trips_router)
from Backend.api.local_verification import router as local_verification_router
app.include_router(local_verification_router)
from Backend.api.admin_quotes import router as admin_quote_router
app.include_router(admin_quote_router)
from Backend.api.manual_quote_lookup import router as manual_quote_router
app.include_router(manual_quote_router)
from Backend.api.real_plans import router as real_plans_router
app.include_router(real_plans_router)
from Backend.api.agent_plan import router as agent_plan_router
app.include_router(agent_plan_router)
if os.getenv('ROAMIFY_LOCAL_PRESENTATION') == '1':
    from Backend.api.hunza_demo import router as demo_router
    app.include_router(demo_router)
from Backend.api.manual_bookings import router as manual_booking_router
app.include_router(manual_booking_router)


@app.exception_handler(CatalogChoiceError)
async def invalid_choice(request: Request, error: CatalogChoiceError):
    return JSONResponse(status_code=422, content={'detail': [{'loc': ['body', error.field],
        'type': 'value_error', 'msg': str(error)}]})


@app.exception_handler(PlanningOptionsError)
async def missing_options(request: Request, error: PlanningOptionsError):
    return JSONResponse(status_code=422, content={'detail': [{'loc':['body'], 'type':error.code, 'msg':str(error)}],
        'error': {'code':error.code,'request_id':request.state.request_id}})
app.add_middleware(CORSMiddleware, allow_origins=['http://localhost:3000', 'http://127.0.0.1:3000','http://localhost:3001','http://127.0.0.1:3001'],
                   allow_methods=['GET', 'POST','DELETE'], allow_headers=['Content-Type','Authorization','Idempotency-Key'],expose_headers=['X-Request-ID'])


@app.middleware('http')
async def request_identity(request: Request, call_next):
    request.state.request_id = uuid4().hex
    from Backend.product_mode import product_mode,blocked_sample_path
    if product_mode()=='real' and blocked_sample_path(request.url.path):
        return JSONResponse(status_code=503,headers={'Cache-Control':'no-store','X-Request-ID':request.state.request_id},content={
            'detail':'This workflow needs connected real services. No fictional total, simulated account, payment or booking is available.',
            'code':'REAL_SERVICE_NOT_CONNECTED'})
    response = await call_next(request)
    response.headers['X-Request-ID'] = request.state.request_id
    if request.url.path.startswith(('/api/admin','/api/v2/results','/api/v2/saved-plans','/api/v2/auth','/api/v2/assistant','/api/v2/demo-receipts','/api/v2/plan-jobs','/api/v2/pricing','/api/v2/recommendations','/api/real')):
        response.headers['Cache-Control']='no-store'
    return response


@app.exception_handler(StorageUnavailable)
async def unavailable_saved_storage(request: Request, error: StorageUnavailable):
    logger.error('code=SAVED_TRIPS_UNAVAILABLE request_id=%s',request.state.request_id)
    return JSONResponse(status_code=503,content={'error':{'code':'SAVED_TRIPS_UNAVAILABLE',
        'message':'Saved trips are temporarily unavailable. Please retry.','request_id':request.state.request_id}})


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, error: RequestValidationError):
    # Preserve frontend field mapping without reflecting input or exception context.
    detail = [{'loc': item['loc'], 'type': item['type'], 'msg': item['msg']}
              for item in error.errors()]
    return JSONResponse(status_code=422, content={'detail': detail},
                        headers={'X-Request-ID': request.state.request_id})


@app.get('/api/health')
def health():
    from Backend.product_mode import product_mode
    return {'status': 'ok', 'mode': product_mode()}


@app.get('/api/health/live')
def live():
    return {'status': 'ok', 'service': 'roamify-api'}


@app.get('/api/health/ready')
def ready():
    snapshot = catalog.snapshot()
    return {'status': 'ready', 'service': 'roamify-api', 'catalog_backend': get_settings().catalog_backend,
            'catalog_revision': snapshot.revision}


@app.exception_handler(CatalogUnavailable)
async def unavailable_catalog(request: Request, error: CatalogUnavailable):
    logger.error('code=CATALOG_UNAVAILABLE request_id=%s', request.state.request_id)
    return JSONResponse(status_code=503, content={'error': {
        'code': 'CATALOG_UNAVAILABLE', 'message': 'The travel catalog is temporarily unavailable.',
        'retryable': True, 'request_id': request.state.request_id}})


@app.get('/api/destinations', response_model=list[Destination], response_model_exclude_unset=True)
def destinations():
    return catalog.destinations()


@app.post('/api/plan', response_model=PlanV1, response_model_exclude_unset=True)
def create_plan(trip: TripRequest):
    return to_v1(build_plan(trip))


@app.get('/api/weather', response_model=Forecast)
def weather_lookup(query: Annotated[WeatherQuery, Query()]):
    return lookup_forecast(query)


@app.exception_handler(ValidationError)
@app.exception_handler(ValueError)
@app.exception_handler(ResponseValidationError)
async def invalid_service_output(request: Request, error: Exception):
    request_id = getattr(request.state, 'request_id', uuid4().hex)
    logger.error('code=PLAN_VALIDATION_FAILED request_id=%s', request_id)
    return JSONResponse(status_code=503, content={'error': {
        'code': 'PLAN_VALIDATION_FAILED', 'message': 'The planning service could not verify this itinerary. Please retry.',
        'retryable': True, 'request_id': request_id,
    }}, headers={'X-Request-ID': request_id})
