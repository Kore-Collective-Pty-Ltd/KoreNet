from __future__ import annotations
import os
from dataclasses import dataclass, field
from typing import Optional

def _get_bool(name: str, default: bool=False)->bool:
    raw=os.getenv(name); return default if raw is None else raw.strip().lower() in {"1","true","yes","on"}
def _get_int(name:str,default:int)->int:
    raw=os.getenv(name)
    try: return default if raw is None or not raw.strip() else int(raw)
    except ValueError: return default
def _get_float(name:str,default:float)->float:
    raw=os.getenv(name)
    try: return default if raw is None or not raw.strip() else float(raw)
    except ValueError: return default
@dataclass(frozen=True)
class Settings:
    service_name:str="omega10-treasury-os"; version:str="1.0.0"
    treasury_api_base_url:Optional[str]=field(default_factory=lambda:(os.getenv("TOS_TREASURY_API_BASE_URL") or "").strip() or None)
    treasury_snapshot_path:str=field(default_factory=lambda:os.getenv("TOS_TREASURY_SNAPSHOT_PATH","/api/v1/treasury-mirror/snapshot").strip() or "/api/v1/treasury-mirror/snapshot")
    treasury_api_bearer:Optional[str]=field(default_factory=lambda:(os.getenv("TOS_TREASURY_API_BEARER") or "").strip() or None)
    korenet_jwt_secret:Optional[str]=field(default_factory=lambda:(os.getenv("KORENET_JWT_SECRET") or "").strip() or None)
    korenet_jwt_issuer:str=field(default_factory=lambda:os.getenv("KORENET_JWT_ISSUER","korenet.cloud")); korenet_jwt_audience:str=field(default_factory=lambda:os.getenv("KORENET_JWT_AUDIENCE","api.korenet.cloud")); korenet_jwt_subject:str=field(default_factory=lambda:os.getenv("KORENET_JWT_SUBJECT","omega10-treasury-os")); upstream_timeout_seconds:float=field(default_factory=lambda:_get_float("TOS_UPSTREAM_TIMEOUT_SECONDS",10.0))
    jwt_public_key:Optional[str]=field(default_factory=lambda:(os.getenv("KORENET_JWT_PUBLIC_KEY") or "").strip() or None); auth_enforce:bool=field(default_factory=lambda:_get_bool("TOS_AUTH_ENFORCE",False)); auth_audience:str=field(default_factory=lambda:os.getenv("TOS_AUTH_AUDIENCE","korenet-fleet")); auth_issuer:str=field(default_factory=lambda:os.getenv("TOS_AUTH_ISSUER","https://auth.korenet.cloud"))
    lick_key:Optional[str]=field(default_factory=lambda:(os.getenv("TOS_LICK_KEY") or "").strip() or None); lick_allow_dev_key:bool=field(default_factory=lambda:_get_bool("TOS_LICK_ALLOW_DEV_KEY",False))
    service_bus_fqdn:Optional[str]=field(default_factory=lambda:(os.getenv("SERVICE_BUS_NAMESPACE_FQDN") or "").strip() or None); event_topic:str=field(default_factory=lambda:os.getenv("TOS_EVENT_TOPIC","settlement-events")); error_topic:str=field(default_factory=lambda:os.getenv("TOS_ERROR_TOPIC","korenet-settlement-errors"))
    pg_connection_string:Optional[str]=field(default_factory=lambda:(os.getenv("KORENET_PG_CONNECTION_STRING") or "").strip() or None); pg_min_pool:int=field(default_factory=lambda:_get_int("TOS_PG_MIN_POOL",1)); pg_max_pool:int=field(default_factory=lambda:_get_int("TOS_PG_MAX_POOL",8))
    base_currency:str=field(default_factory=lambda:os.getenv("TOS_BASE_CURRENCY","USD").upper()); lcr_floor:float=field(default_factory=lambda:_get_float("TOS_LCR_FLOOR",1.0)); stress_outflow_factor:float=field(default_factory=lambda:_get_float("TOS_STRESS_OUTFLOW_FACTOR",1.15)); concentration_threshold:float=field(default_factory=lambda:_get_float("TOS_CONCENTRATION_THRESHOLD",0.4)); funding_horizon_hours:int=field(default_factory=lambda:_get_int("TOS_FUNDING_HORIZON_HOURS",24))
    otel_exporter_endpoint:Optional[str]=field(default_factory=lambda:(os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT") or "").strip() or None); app_insights_connection:Optional[str]=field(default_factory=lambda:(os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING") or "").strip() or None); health_port:int=field(default_factory=lambda:_get_int("HEALTH_PORT",8080))
    @property
    def persistence_enabled(self)->bool:return self.pg_connection_string is not None
_settings:Optional[Settings]=None
def get_settings()->Settings:
    global _settings
    if _settings is None:_settings=Settings()
    return _settings
