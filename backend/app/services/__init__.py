"""Backend service package."""

__all__ = ["run_investigation"]


def __getattr__(name: str):
    if name == "run_investigation":
        from app.services.pipeline import run_investigation

        return run_investigation
    raise AttributeError(f"{name!r} is not exported by {__name__!r}")
