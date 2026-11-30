from fastapi import FastAPI

from src.controllers.upload_controller import router as upload_router

app = FastAPI(title="DocPilot")
app.include_router(upload_router)
