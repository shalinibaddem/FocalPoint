from celery import Celery

from backend.app.config import get_settings

settings = get_settings()
celery_app = Celery(
	"starr_claims",
	broker=settings.redis_url,
	backend=settings.redis_url,
	include=["backend.app.worker"],
)
celery_app.conf.update(task_track_started=True, task_acks_late=True, worker_prefetch_multiplier=1)
