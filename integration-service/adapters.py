import os
from dataclasses import dataclass
from typing import Literal

import httpx
from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from contracts import Branch, BranchPlace, Identifier, ParkingCatalog, ReviewEntry, Reviews, SpillSpotPayload


class Settings(BaseModel):
    jalurbelajar_mode: Literal["mock", "live"] = "mock"
    jalurbelajar_base_url: str = "https://pawm-tst-jaya.stei.site/api"
    jalurbelajar_branches_path: str = "/branches"
    jalurbelajar_branch_path: str = "/branches/{id}"
    jalurbelajar_places_path: str = "/places"
    jalurbelajar_list_field: str = ""
    jalurbelajar_detail_field: str = ""
    jalurbelajar_api_key: str = Field("", repr=False)
    spillspot_base_url: str = "https://spillspot.alsy.online/api"
    spillspot_review_path: str = "/review/{place_id}"
    spillspot_mode: Literal["auto", "sample", "mapped"] = "auto"
    spillspot_sample_place_id: Identifier = "test"
    spillspot_rating_divisor: float = Field(10, gt=0, allow_inf_nan=False)
    spillspot_api_key: str = Field("", repr=False)
    parkirkita_base_url: str = "https://kitamantap.stei.site/api"
    parkirkita_mode: Literal["partner", "public"] = "partner"
    parkirkita_api_key: str = Field("", repr=False)
    upstream_timeout_seconds: float = Field(5, gt=0, le=30)
    stale_cache_seconds: float = Field(300, ge=0, le=1800)

    @classmethod
    def from_env(cls):
        return cls.model_validate({
            name: os.environ[name.upper()]
            for name in cls.model_fields
            if name.upper() in os.environ
        })


MOCK_BRANCHES = {
    "mock-ganesha": Branch(
        id="mock-ganesha", name="Cabang konsultasi Ganesha (mock)",
        address="Contoh lokasi di sekitar Jl. Ganesha, Bandung",
        latitude=-6.8915, longitude=107.6107, place_id="mock-place-ganesha",
    ),
    "mock-dago": Branch(
        id="mock-dago", name="Cabang konsultasi Dago (mock)",
        address="Contoh lokasi di sekitar Dago, Bandung",
        latitude=-6.8869, longitude=107.6138,
    ),
}
MOCK_REVIEWS = {
    "mock-place-ganesha": {
        "rating": 48,
        "jumlah": 2,
        "konten": [
            {"nama": "Penguji A (mock)", "judul": "Mudah ditemukan",
             "deskripsi": "Contoh ulasan demo.", "rating": 50},
            {"nama": "Penguji B (mock)", "judul": "Lokasi jelas",
             "deskripsi": "Contoh ulasan demo kedua.", "rating": 46},
        ],
    },
}
BRANCH_LIST = TypeAdapter(list[Branch])
BRANCH_PLACES = TypeAdapter(list[BranchPlace])


class UpstreamUnavailable(Exception):
    pass


class UpstreamNotFound(Exception):
    pass


@dataclass
class Adapters:
    settings: Settings
    client: httpx.AsyncClient

    async def get(self, base_url, path, *, key="", params=None):
        headers = {"X-API-Key": key} if key else {}
        try:
            response = await self.client.get(
                f"{base_url.rstrip('/')}/{path.lstrip('/')}", headers=headers, params=params
            )
            if response.status_code == 404:
                raise UpstreamNotFound
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise UpstreamUnavailable from exc

    async def branches(self) -> list[Branch]:
        if self.settings.jalurbelajar_mode == "mock":
            return list(MOCK_BRANCHES.values())
        try:
            payload = await self.get(
                self.settings.jalurbelajar_base_url, self.settings.jalurbelajar_branches_path,
                key=self.settings.jalurbelajar_api_key,
            )
            return BRANCH_LIST.validate_python(unwrap(payload, self.settings.jalurbelajar_list_field))
        except (UpstreamNotFound, ValidationError) as exc:
            raise UpstreamUnavailable from exc

    async def branch(self, branch_id: str) -> Branch:
        if self.settings.jalurbelajar_mode == "mock":
            branch = MOCK_BRANCHES.get(branch_id)
            if branch is None:
                raise UpstreamNotFound
            return branch
        try:
            payload = await self.get(
                self.settings.jalurbelajar_base_url,
                self.settings.jalurbelajar_branch_path.replace("{id}", branch_id),
                key=self.settings.jalurbelajar_api_key,
            )
            branch = Branch.model_validate(unwrap(payload, self.settings.jalurbelajar_detail_field))
        except ValidationError as exc:
            raise UpstreamUnavailable from exc
        if branch.id != branch_id:
            raise UpstreamUnavailable
        return branch

    async def places(self) -> list[BranchPlace]:
        try:
            payload = await self.get(
                self.settings.jalurbelajar_base_url, self.settings.jalurbelajar_places_path,
                key=self.settings.jalurbelajar_api_key,
            )
            return BRANCH_PLACES.validate_python(unwrap(payload, "items"))
        except (UpstreamNotFound, ValidationError) as exc:
            raise UpstreamUnavailable from exc

    async def reviews(self, place_id: str, *, mode: Literal["mock", "sample", "live"]) -> Reviews:
        if mode == "mock":
            payload = MOCK_REVIEWS.get(place_id)
            if payload is None:
                raise UpstreamNotFound
        else:
            payload = await self.get(
                self.settings.spillspot_base_url,
                self.settings.spillspot_review_path.replace("{place_id}", place_id),
                key=self.settings.spillspot_api_key,
            )
        try:
            parsed = SpillSpotPayload.model_validate(payload)
            divisor = 10 if mode == "mock" else self.settings.spillspot_rating_divisor
            return Reviews(
                rating=parsed.rating / divisor if parsed.rating is not None else None,
                count=parsed.jumlah,
                demo_data=mode != "live" or parsed.demo_data,
                provider_place_id=None if mode == "mock" else place_id,
                items=[
                    ReviewEntry(name=entry.nama, title=entry.judul,
                                description=entry.deskripsi, rating=entry.rating / divisor)
                    for entry in parsed.konten
                ],
            )
        except ValidationError as exc:
            raise UpstreamUnavailable from exc

    async def parking(self, branch: Branch, radius_km: float) -> ParkingCatalog:
        path = "/public/parking/nearby"
        key = self.settings.parkirkita_api_key
        if self.settings.parkirkita_mode == "public":
            path = "/parking"
            key = ""
        try:
            payload = await self.get(
                self.settings.parkirkita_base_url, path, key=key,
                params={"lat": branch.latitude, "lon": branch.longitude, "radius_km": radius_km},
            )
            return ParkingCatalog.model_validate(payload)
        except (UpstreamNotFound, ValidationError) as exc:
            raise UpstreamUnavailable from exc


def unwrap(payload, field):
    if not field:
        return payload
    if not isinstance(payload, dict) or field not in payload:
        raise UpstreamUnavailable
    return payload[field]
