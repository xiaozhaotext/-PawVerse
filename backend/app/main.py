import asyncio
from contextlib import asynccontextmanager, suppress
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from .api import router, public_router
from .core import ROOT
from .services import worker

@asynccontextmanager
async def lifespan(app):
    task=asyncio.create_task(worker())
    yield
    task.cancel()
    with suppress(asyncio.CancelledError):await task
app=FastAPI(title='PawVerse API',version='0.1.0',lifespan=lifespan)
@app.middleware('http')
async def origin_guard(request:Request,call_next):
    if request.method not in ('GET','HEAD','OPTIONS'):
        origin=request.headers.get('origin')
        if origin and origin not in ('http://127.0.0.1:8766','http://localhost:8766','http://127.0.0.1:5173','http://localhost:5173'):
            return JSONResponse({'detail':'不允许的请求来源'},status_code=403)
    response=await call_next(request)
    response.headers['X-Content-Type-Options']='nosniff'
    return response
app.include_router(router)
app.include_router(public_router)
dist=ROOT/'frontend'/'dist'
if dist.exists():
    app.mount('/assets',StaticFiles(directory=dist/'assets'),name='assets')
    @app.get('/{path:path}',include_in_schema=False)
    def spa(path:str):
        if path.startswith('api/'):return JSONResponse({'detail':'Not found'},status_code=404)
        return FileResponse(dist/'index.html')
