"""Isolated async Chromium execution with boundary enforcement and observations."""

from dataclasses import dataclass, field
from urllib.parse import urlparse

from playwright.async_api import Browser, BrowserContext, Page, async_playwright

from exploratory_qa_agent.safety import Action, SafetyFilter
from exploratory_qa_agent.schemas import Policy


@dataclass
class Observation:
    event_type: str
    payload: dict


@dataclass
class BrowserResult:
    final_url: str
    observations: list[Observation] = field(default_factory=list)
    screenshot: bytes | None = None


class BrowserSession:
    """One disposable context per task; no persistent storage or downloads."""

    def __init__(self, policy: Policy) -> None:
        self.policy = policy
        self._playwright = None
        self._browser: Browser | None = None
        self.context: BrowserContext | None = None
        self.page: Page | None = None
        self.observations: list[Observation] = []

    async def __aenter__(self) -> "BrowserSession":
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(headless=True)
        self.context = await self._browser.new_context(accept_downloads=False)

        async def guard(route) -> None:
            request = route.request
            parsed = urlparse(request.url)
            if parsed.scheme in {"http", "https"} and parsed.hostname in self.policy.allowed_domains:
                await route.continue_()
            else:
                self.observations.append(Observation("blocked_request", {"url": request.url, "reason": "unauthorized_domain"}))
                await route.abort()

        await self.context.route("**/*", guard)
        self.page = await self.context.new_page()
        self.page.on("console", lambda message: self.observations.append(Observation("console", {"type": message.type, "text": message.text})))
        self.page.on("pageerror", lambda error: self.observations.append(Observation("page_error", {"message": str(error)})))
        self.page.on("response", self._on_response)
        return self

    def _on_response(self, response) -> None:
        if response.status >= 400:
            self.observations.append(Observation("http_error", {"url": response.url, "status": response.status}))

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if self.context:
            await self.context.close()
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()

    async def execute(self, action: Action, safety: SafetyFilter | None = None) -> BrowserResult:
        decision = (safety or SafetyFilter()).evaluate(self.policy, action)
        if not decision.allowed:
            self.observations.append(Observation("skipped_action", {"kind": action.kind, "target": action.target, "reason": decision.reason}))
            return BrowserResult(final_url=self.page.url if self.page else "", observations=list(self.observations))
        if not self.page:
            raise RuntimeError("browser session is not active")
        if action.kind == "navigate":
            await self.page.goto(action.target, wait_until="domcontentloaded")
        elif action.kind == "click":
            await self.page.locator(action.target).click()
        elif action.kind == "fill":
            await self.page.locator(action.target).fill(action.selector or "")
        elif action.kind == "select":
            await self.page.locator(action.target).select_option(action.selector or "")
        elif action.kind == "press":
            await self.page.locator(action.target).press(action.selector or "Enter")
        screenshot = await self.page.screenshot() if self.page else None
        return BrowserResult(final_url=self.page.url, observations=list(self.observations), screenshot=screenshot)
