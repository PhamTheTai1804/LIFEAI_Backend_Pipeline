import os
from celery import Celery

BROKER = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0")
BACKEND = os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/0")

celery_app = Celery("lifeai", broker=BROKER, backend=BACKEND)
celery_app.conf.task_soft_time_limit = 300
celery_app.conf.worker_prefetch_multiplier = 1


@celery_app.task(bind=True)
def run_pipeline_task(self, run_id):
    from app.services.run_service import execute_run
    execute_run(run_id)
