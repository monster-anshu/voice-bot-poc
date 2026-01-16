from fastapi import APIRouter, status

from state import runtime

router = APIRouter()


@router.get("/api/health", status_code=status.HTTP_200_OK, tags=["health"])
def health():
    return {"status": "ok"}


@router.get("/api/health/workers", status_code=status.HTTP_200_OK, tags=["health"])
def worker_health():
    """Get worker pool statistics for monitoring."""
    if runtime.zmq_master:
        stats = runtime.zmq_master.get_stats()
        return {
            "status": "ok",
            "workers": stats,
            "capacity_available": stats["free"] > 0,
        }
    return {
        "status": "error",
        "message": "Worker pool not initialized",
    }
