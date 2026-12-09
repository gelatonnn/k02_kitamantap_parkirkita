from typing import Annotated, Generic, Literal, TypeVar

from pydantic import AliasChoices, BaseModel, ConfigDict, Field

Identifier = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,160}$")]
Latitude = Annotated[float, Field(ge=-90, le=90)]
Longitude = Annotated[float, Field(ge=-180, le=180)]


class Branch(BaseModel):
    id: Identifier = Field(coerce_numbers_to_str=True)
    name: str = Field(min_length=1, validation_alias=AliasChoices("name", "nama"))
    address: str | None = Field(None, validation_alias=AliasChoices("address", "alamat"))
    latitude: Latitude = Field(validation_alias=AliasChoices("latitude", "lat"))
    longitude: Longitude = Field(validation_alias=AliasChoices("longitude", "lon", "lng"))
    place_id: Identifier | None = None
    data_source: str | None = None
    booking_available: bool | None = None


class BranchPlace(BaseModel):
    branch_id: Identifier = Field(coerce_numbers_to_str=True)
    spillspot_place_id: Identifier | None = None
    data_source: str | None = None


class SpillSpotEntry(BaseModel):
    nama: str
    judul: str
    deskripsi: str
    rating: float = Field(ge=0, allow_inf_nan=False)


class SpillSpotPayload(BaseModel):
    rating: float | None = Field(ge=0, allow_inf_nan=False)
    jumlah: int = Field(ge=0)
    konten: list[SpillSpotEntry]
    demo_data: bool = False


class ReviewEntry(BaseModel):
    name: str
    title: str
    description: str
    rating: float = Field(ge=0, le=5)


class Reviews(BaseModel):
    rating: float | None = Field(ge=0, le=5)
    count: int = Field(ge=0)
    items: list[ReviewEntry]
    demo_data: bool = False
    provider_place_id: Identifier | None = None


class ParkingLocation(BaseModel):
    # Keep additional fields from the existing ParkirKita catalog contract.
    model_config = ConfigDict(extra="allow")

    id: int
    name: str
    latitude: Latitude
    longitude: Longitude
    distance_km: float = Field(ge=0, allow_inf_nan=False)


class ParkingCatalog(BaseModel):
    items: list[ParkingLocation]
    total: int = Field(ge=0)
    demo_data: bool


T = TypeVar("T")


class Section(BaseModel, Generic[T]):
    source: Literal["live", "mock"]
    data: T
    stale: bool = False


class Unavailable(BaseModel):
    source: Literal["unavailable"] = "unavailable"
    data: None = None
    reason: Literal[
        "missing_place_id", "not_configured", "no_reviews", "upstream_unavailable"
    ]


class Destination(BaseModel):
    branch: Section[Branch]
    reviews: Section[Reviews] | Unavailable
    parking: Section[ParkingCatalog] | Unavailable
    radius_km: float
