"""API Gateway: routing and rate-limit middleware for external traffic."""


class RateLimitMiddleware:
    """Token-bucket rate limiting per API key."""

    def __init__(self, requests_per_minute: int = 120):
        self.requests_per_minute = requests_per_minute
