"""Interfaces only: implement after budget, license, access, security and API review."""
from typing import Protocol, Any

class MediaProvider(Protocol):
    def capabilities(self) -> dict[str,Any]: ...
    def estimate(self, request: dict[str,Any]) -> dict[str,Any]: ...
    def submit(self, request: dict[str,Any], reservation_id: str, idempotency_key: str) -> dict[str,Any]: ...
    def poll(self, job_id: str) -> dict[str,Any]: ...
    def cancel(self, job_id: str) -> dict[str,Any]: ...
    def fetch_artifact(self, job_id: str) -> dict[str,Any]: ...

class DisabledProvider:
    """This is the only executable provider adapter in the starter."""
    def capabilities(self):
        return {"enabled":False,"mode":"disabled","commercial_rights":"unverified"}
    def estimate(self, request):
        return {"available":False,"currency":"USD","maximum_cost":None}
    def submit(self, request, reservation_id, idempotency_key):
        raise RuntimeError("Paid/live generation disabled in starter")
    def poll(self,job_id):
        raise RuntimeError("No live job exists")
    def cancel(self,job_id):
        raise RuntimeError("No live job exists")
    def fetch_artifact(self,job_id):
        raise RuntimeError("No live artifact exists")
