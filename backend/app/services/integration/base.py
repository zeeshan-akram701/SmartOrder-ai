"""Hand-off of confirmed orders to a commerce system (MaalHub later).

SmartOrder AI never talks to MaalHub's database. It only calls an adapter with
a clean, confirmed payload. Today there is no MaalHub, so the default adapter
just answers 'not_configured' and the order stays in SmartOrder only.
"""

from dataclasses import dataclass
from typing import Protocol

from app.core.config import Settings


@dataclass
class IntegrationResult:
    target: str
    status: str  # not_configured | pending | succeeded | failed
    external_order_id: str | None = None
    message: str | None = None


class CommerceIntegration(Protocol):
    def submit_confirmed_order(self, payload: dict, idempotency_key: str) -> IntegrationResult: ...


class NotConfiguredIntegration:
    """Local demo mode: nothing is sent anywhere."""

    def submit_confirmed_order(self, payload: dict, idempotency_key: str) -> IntegrationResult:
        return IntegrationResult(
            target="maalhub",
            status="not_configured",
            message="MaalHub is not connected yet. The order is saved in SmartOrder only.",
        )


def get_integration(settings: Settings) -> CommerceIntegration:
    # When MaalHub exists, return a MaalHubIntegration here if
    # settings.maalhub_api_base_url is set.
    return NotConfiguredIntegration()
