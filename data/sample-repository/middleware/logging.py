"""Structured request logging middleware, required on every service per
the Engineering Handbook's health-check/logging principle."""
import logging
import time

logger = logging.getLogger("nexora.request")


async def logging_middleware(request, call_next):
    start = time.time()
    response = await call_next(request)
    logger.info("%s %s -> %s (%.1fms)", request.method, request.url.path, response.status_code, (time.time() - start) * 1000)
    return response
