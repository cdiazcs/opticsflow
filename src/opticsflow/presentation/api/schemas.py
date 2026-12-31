"""Contratos HTTP. El dominio decide si la ficha comercial es válida."""
from typing import Literal

from pydantic.json_schema import SkipJsonSchema

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from ...domain.products import MAX_COPIAS

EXAMPLE = dict(codigo="00000007", categoria="UNISEX", marca="DEMO", modelo="M1",
               color="AZUL", talla="52", precio="12.50", copias=1)


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class ProductCreate(Input):
    model_config = ConfigDict(json_schema_extra={"examples": [EXAMPLE]})
    codigo: str
    categoria: str
    marca: str
    modelo: str
    color: str = ""
    talla: str = ""
    precio: str | int | float
    copias: int | str = 1


class Registration(ProductCreate):
    unit_cost:str|int|float|None=None
    initial_quantity:int=Field(default=0,ge=0,le=999999999)

class ProductUpdate(Input):
    unit_cost:str|int|float|None=None
    physical_quantity:int|None=Field(default=None,ge=0,le=999999999)
    expected_stock:int|None=Field(default=None,ge=0,le=999999999)
    reason:str|None=Field(default=None,max_length=160)
    model_config = ConfigDict(json_schema_extra={"examples": [{"precio": "14.50"}]})
    categoria: str | SkipJsonSchema[None] = Field(default_factory=lambda: None)
    marca: str | SkipJsonSchema[None] = Field(default_factory=lambda: None)
    modelo: str | SkipJsonSchema[None] = Field(default_factory=lambda: None)
    color: str | SkipJsonSchema[None] = Field(default_factory=lambda: None)
    talla: str | SkipJsonSchema[None] = Field(default_factory=lambda: None)
    precio: str | int | float | SkipJsonSchema[None] = Field(default_factory=lambda: None)
    copias: int | str | SkipJsonSchema[None] = Field(default_factory=lambda: None)

    @model_validator(mode="after")
    def campos(self):
        if not self.model_fields_set or any(getattr(self, k) is None for k in self.model_fields_set if k!="unit_cost"):
            raise ValueError("Indica al menos un campo sin valores nulos.")
        if self.physical_quantity is not None and (self.expected_stock is None or not (self.reason or "").strip()):
            raise ValueError("Indica saldo anterior y motivo del ajuste.")
        return self


class ProductResponse(BaseModel):
    product_id:str
    model_config = ConfigDict(json_schema_extra={"examples": [dict(EXAMPLE, active=True)]})
    codigo: str
    categoria: str
    marca: str
    modelo: str
    color: str
    talla: str
    precio: str
    copias: int
    active: bool
    stock:int=0
    cost:int|None=None
    state:Literal["ACTIVE","ARCHIVED"]="ACTIVE"
    profit:str|None=None
    margin:str|None=None
    investment:str|None=None
    potential:str="0.00"
    print_warning: str = ""


class CatalogQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    q: str = Field(default="", max_length=160)
    marca: str = Field(default="", max_length=160)
    categoria: str = Field(default="", max_length=160)
    status: Literal["active", "inactive", "all"] = "active"
    sort: Literal["codigo", "marca", "modelo", "categoria", "precio"] = "codigo"
    order: Literal["asc", "desc"] = "asc"
    page: int = Field(default=1, ge=1, le=1000000)
    page_size: int = Field(default=25, ge=1, le=100)


class PaginationMetadata(BaseModel):
    page: int
    page_size: int
    total: int
    pages: int


class ProductSummary(ProductResponse):
    stock: int
    cost: int | None


class ProductListResponse(BaseModel):
    items: list[ProductSummary]
    pagination: PaginationMetadata


class ErrorInfo(BaseModel):
    code: str
    message: str
    details: dict = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [
        {"error": {"code": "PRODUCT_ALREADY_EXISTS", "message": "Conflicto de identidad o estado.",
                   "details": {}}}
    ]})
    error: ErrorInfo


class LabelRequest(Input):
    model_config = ConfigDict(json_schema_extra={"examples": [{"copies": {"00000007": 2}}]})
    copies: dict[str, StrictInt] = Field(min_length=1, max_length=MAX_COPIAS)


RowStatus = Literal["new", "existing", "incomplete", "conflict"]


class DraftProduct(ProductCreate):
    """La hoja puede contener una ficha incompleta para corregir."""
    codigo: str = ""
    categoria: str = ""
    marca: str = ""
    modelo: str = ""
    precio: str | int | float = ""


class ImportRow(Input):
    # Aceptar la fila devuelta en preview, sin confiar en su clasificación.
    status: RowStatus | None = Field(default=None, exclude=True)
    sheet: str = Field(min_length=1, max_length=255)
    row: int = Field(ge=1, le=10000)
    product: DraftProduct


class ImportBatch(Input):
    model_config = ConfigDict(json_schema_extra={"examples": [
        {"rows": [{"sheet": "Demo", "row": 2, "product": EXAMPLE}]}
    ]})
    rows: list[ImportRow] = Field(min_length=1, max_length=10000)


class ImportResult(ImportRow):
    status: RowStatus = Field(exclude=False)


class Summary(BaseModel):
    total: int = 0
    new: int = 0
    existing: int = 0
    incomplete: int = 0
    conflict: int = 0


class ImportValidationResponse(BaseModel):
    sheets: list[str] = Field(default_factory=list)
    rows: list[ImportResult] = Field(default_factory=list)
    summary: Summary = Field(default_factory=Summary)
