from fastapi import APIRouter

router = APIRouter(tags=["salud"])


@router.get("/salud")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "elt"}
