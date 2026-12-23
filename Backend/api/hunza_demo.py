"""Local presentation stream. No saved trips, quote writes or booking actions."""
import asyncio
import json
import os
from threading import Event, Lock
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from Agents.hunza_presentation import DemoRequest, HunzaPresentation
from Agents.tool_runtime import AgentFailure, AgentStopped
from Backend.settings import gemini_key

router = APIRouter()
_running = Lock()


@router.post('/api/demo/hunza/agents')
async def generate(body: DemoRequest, request: Request):
    if (os.getenv('ROAMIFY_LOCAL_PRESENTATION') != '1' or not request.client or
            request.client.host not in ('127.0.0.1', '::1') or
            request.headers.get('origin') not in ('http://localhost:3001','http://127.0.0.1:3001')):
        raise HTTPException(404, detail='Local presentation only.')
    if not gemini_key():
        raise HTTPException(503, detail='Gemini is not configured.')
    loop = asyncio.get_running_loop()
    queue = asyncio.Queue()
    stop = Event()

    def emit(**event):
        loop.call_soon_threadsafe(queue.put_nowait, event)

    def control():
        if stop.is_set():
            raise AgentStopped()

    def run():
        if not _running.acquire(blocking=False):
            emit(error='DEMO_BUSY')
            return
        try:
            workflow = HunzaPresentation(body, control=control,
                progress=lambda role,status:emit(role=role,status=status))
            emit(forecast=workflow.forecast)
            workflow.tool_progress = lambda role,name,status:emit(role=role,tool=name,status=status)
            emit(result=workflow.run())
        except AgentFailure as exc:
            emit(error=exc.code)
        except AgentStopped:
            return
        except Exception:
            emit(error='DEMO_FAILED')
        finally:
            _running.release()

    async def stream():
        task = loop.run_in_executor(None,run)
        try:
            while True:
                event = await queue.get()
                yield json.dumps(event,ensure_ascii=False)+'\n'
                if 'result' in event or 'error' in event:
                    break
        finally:
            stop.set()
            if task.done():
                task.result()

    return StreamingResponse(stream(), media_type='application/x-ndjson',
        headers={'Cache-Control':'no-store','X-Accel-Buffering':'no'})
