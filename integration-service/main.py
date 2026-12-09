import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from adapters import Adapters, Settings, UpstreamNotFound, UpstreamUnavailable
from cache import LastSuccessfulResponse
from contracts import Branch, Destination, Identifier, ParkingCatalog, Reviews, Section, Unavailable


def create_app(settings: Settings, *, transport: httpx.AsyncBaseTransport | None = None):
    cache = LastSuccessfulResponse(settings.stale_cache_seconds)

    @asynccontextmanager
    async def lifespan(app):
        async with httpx.AsyncClient(
            timeout=settings.upstream_timeout_seconds, transport=transport, follow_redirects=False
        ) as client:
            app.state.adapters = Adapters(settings, client)
            yield

    app = FastAPI(title="ParkirKita Integration API", version="0.1.0", lifespan=lifespan)
    demo_dir = Path(__file__).with_name("demo")
    app.mount("/demo-assets", StaticFiles(directory=demo_dir), name="demo-assets")

    @app.get("/demo", include_in_schema=False)
    async def demo():
        return FileResponse(demo_dir / "index.html")

    async def reviews_for(adapters: Adapters, branch: Branch):
        place_id = branch.place_id
        local_branch = settings.jalurbelajar_mode == "mock"
        mapping_stale = False
        if settings.spillspot_mode == "sample" and (
            (local_branch and place_id is not None)
            or (branch.data_source == "demo" and place_id is None)
        ):
            mode = "sample"
            place_id = settings.spillspot_sample_place_id
        elif settings.spillspot_mode == "mapped" and not local_branch:
            try:
                places, mapping_stale = await cache.fetch("places", adapters.places)
            except UpstreamUnavailable:
                return Unavailable(reason="upstream_unavailable")
            mapping = next((item for item in places if item.branch_id == branch.id), None)
            place_id = mapping.spillspot_place_id if mapping else None
            mode = "sample" if mapping and mapping.data_source == "demo" else "live"
        else:
            mode = "mock" if local_branch else "live"
        if place_id is None:
            return Unavailable(reason="missing_place_id")
        try:
            data, stale = await cache.fetch(("reviews", place_id, mode), adapters.reviews, place_id, mode=mode)
            return Section[Reviews](
                source="mock" if mode == "mock" else "live", data=data, stale=stale or mapping_stale
            )
        except UpstreamNotFound:
            return Unavailable(reason="no_reviews")
        except UpstreamUnavailable:
            return Unavailable(reason="upstream_unavailable")

    async def parking_for(adapters: Adapters, branch: Branch, radius_km: float):
        if settings.parkirkita_mode == "partner" and not settings.parkirkita_api_key:
            return Unavailable(reason="not_configured")
        try:
            key = ("parking", branch.latitude, branch.longitude, radius_km)
            data, stale = await cache.fetch(key, adapters.parking, branch, radius_km)
            return Section[ParkingCatalog](source="live", data=data, stale=stale)
        except UpstreamUnavailable:
            return Unavailable(reason="upstream_unavailable")

    @app.get("/integration/health")
    async def health():
        return {"status": "ok", "jalurbelajar_mode": settings.jalurbelajar_mode}

    @app.get("/integration/branches", response_model=Section[list[Branch]])
    async def branches(q: Annotated[str | None, Query(max_length=120)] = None):
        try:
            data, stale = await cache.fetch("branches", app.state.adapters.branches)
        except UpstreamUnavailable:
            raise HTTPException(502, "Daftar cabang JalurBelajar tidak tersedia") from None
        if q:
            terms = q.casefold().split()
            data = [
                branch for branch in data
                if all(term in f"{branch.name} {branch.address or ''}".casefold() for term in terms)
            ]
        return Section[list[Branch]](source=settings.jalurbelajar_mode, data=data, stale=stale)

    @app.get("/integration/branches/{branch_id}", response_model=Destination)
    async def destination(
        branch_id: Identifier,
        radius_km: Annotated[float, Query(gt=0, le=20)] = 3,
    ):
        adapters = app.state.adapters
        try:
            branch, stale = await cache.fetch(("branch", branch_id), adapters.branch, branch_id)
        except UpstreamNotFound:
            raise HTTPException(404, "Cabang tidak ditemukan") from None
        except UpstreamUnavailable:
            raise HTTPException(502, "Detail cabang JalurBelajar tidak tersedia") from None
        reviews, parking = await asyncio.gather(
            reviews_for(adapters, branch), parking_for(adapters, branch, radius_km)
        )
        return Destination(
            branch=Section[Branch](source=settings.jalurbelajar_mode, data=branch, stale=stale),
            reviews=reviews,
            parking=parking,
            radius_km=radius_km,
        )

    return app


load_dotenv(Path(__file__).with_name(".env"))
app = create_app(Settings.from_env())
