

echo "Starting celery worker in background..."
celery -A app.workers.worker:celery_app worker --loglevel=info &

echo "Starting uvicorn..."
uvicorn app.main:app --host 0.0.0.0 --port 8000
