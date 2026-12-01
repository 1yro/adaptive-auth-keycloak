"""API HTTP du moteur. Réservée à Keycloak : jeton de service obligatoire, jamais publiée sur l'hôte."""

import hmac
import logging
import time
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

MAX_BODY_BYTES = 16 * 1024
LOG = logging.getLogger("risk")


class Attempt(BaseModel):
    """Les champs saisis ou envoyés par le navigateur sont bornés, jamais interprétés ici."""

    model_config = ConfigDict(extra="forbid")

    username: str | None = Field(None, max_length=2048)
    ip: str | None = Field(None, max_length=2048)
    user_agent: str | None = Field(None, max_length=2048)
    device_token: str | None = Field(None, max_length=2048)
    timestamp: AwareDatetime | None = None


class Event(Attempt):
    type: Literal["success", "failure"]


class Account(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str = Field(min_length=1, max_length=2048)


def create_app(service, service_token: bytes) -> FastAPI:
    app = FastAPI(title="Moteur de risque", docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def limit_body(request: Request, call_next):
        declared = request.headers.get("content-length")
        if declared is not None and (not declared.isdigit() or int(declared) > MAX_BODY_BYTES):
            return JSONResponse({"detail": "corps trop volumineux"}, status_code=413)
        return await call_next(request)

    def require_token(request: Request):
        scheme, _, supplied = request.headers.get("authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not hmac.compare_digest(supplied.encode("utf-8"), service_token):
            raise HTTPException(status_code=401, detail="jeton de service requis", headers={"WWW-Authenticate": "Bearer"})

    @app.get("/health")
    def health():
        if not service.store.ping():
            raise HTTPException(status_code=503, detail="base indisponible")
        return {"status": "ok"}

    @app.get("/v1/policy", dependencies=[Depends(require_token)])
    def policy():
        return service.policy.as_dict()

    @app.post("/v1/evaluate", dependencies=[Depends(require_token)])
    def evaluate(attempt: Attempt):
        started = time.perf_counter()
        decision = service.evaluate(attempt.username, attempt.ip, attempt.user_agent, attempt.device_token, attempt.timestamp)
        fired = [signal.id for signal in decision.signals if signal.fired]
        LOG.info("decision level=%s score=%s fired=%s cold=%s policy=%s",
                 decision.level, decision.score, ",".join(fired) or "-", decision.cold_start, decision.policy_version)
        body = decision.as_dict()
        body["evaluated_in_ms"] = round((time.perf_counter() - started) * 1000, 2)
        return body

    @app.post("/v1/events", status_code=202, dependencies=[Depends(require_token)])
    def record(event: Event):
        if event.type == "success":
            if not event.username or not event.username.strip():
                raise HTTPException(status_code=422, detail="un succès exige un nom de compte")
            service.record_success(event.username, event.ip, event.user_agent, event.device_token, event.timestamp)
        else:
            service.record_failure(event.username, event.ip, event.user_agent, event.timestamp)
        return {"status": "recorded"}

    @app.post("/v1/devices/revoke", dependencies=[Depends(require_token)])
    def revoke(account: Account):
        return {"revoked": service.revoke_devices(account.username)}

    @app.post("/v1/maintenance/purge", dependencies=[Depends(require_token)])
    def purge():
        return {"removed": service.purge()}

    return app
