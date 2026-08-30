"""Kafka consumer entrypoints for notification events such as
payment.succeeded and user.onboarded."""


def consume_payment_succeeded(event: dict):
    ...


def consume_user_onboarded(event: dict):
    ...
