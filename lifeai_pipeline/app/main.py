from fastapi import FastAPI
from app.api.routes import router
from app.models.db import engine
import app.models.orm as orm

# create db tables
orm.Base.metadata.create_all(bind=engine)

app = FastAPI(title="LIFE AI - Molecule Pipeline")
app.include_router(router)

@app.get("/")
def read_root():
    return {"status": "ok", "service": "lifeai_pipeline"}
