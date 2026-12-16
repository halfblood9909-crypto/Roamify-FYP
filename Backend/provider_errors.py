"""Translate HTTP failures to safe codes; never expose provider bodies/headers."""
import httpx


def gemini_failure_code(error):
    if isinstance(error, httpx.TimeoutException):
        return 'GEMINI_TIMEOUT'
    if isinstance(error, httpx.HTTPStatusError):
        status = error.response.status_code
        return {401: 'GEMINI_AUTH_ERROR', 403: 'GEMINI_AUTH_ERROR',
                404: 'GEMINI_MODEL_NOT_FOUND', 429: 'GEMINI_RATE_LIMIT',
                400: 'GEMINI_INVALID_CONFIG'}.get(status, 'GEMINI_UNAVAILABLE')
    if isinstance(error, httpx.HTTPError):
        return 'GEMINI_CONNECTION_ERROR'
    return 'GEMINI_INVALID_OUTPUT'


def weather_failure_code(error):
    if isinstance(error, httpx.TimeoutException):
        return 'WEATHER_TIMEOUT'
    if isinstance(error, httpx.HTTPStatusError):
        return 'WEATHER_RATE_LIMIT' if error.response.status_code == 429 else 'WEATHER_UNAVAILABLE'
    if isinstance(error, httpx.HTTPError):
        return 'WEATHER_UNAVAILABLE'
    return 'WEATHER_INVALID_OUTPUT'
