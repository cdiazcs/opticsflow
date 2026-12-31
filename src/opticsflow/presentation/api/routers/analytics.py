from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response
from pydantic import BaseModel, ConfigDict, Field

from ....application.analytics.reports import report
from ....domain.products import clean
from ....domain.sales import SaleError
from ....infrastructure.excel.reports import render
from ..dependencies import Repo

router = APIRouter(tags=["Analítica y reposición"])


class Options(BaseModel):
    model_config = ConfigDict(extra="forbid")
    period: Literal[
        "today",
        "7",
        "30",
        "60",
        "90",
        "month",
        "previous",
        "bimester",
        "quarter",
        "semester",
        "year",
        "custom",
    ] = "30"
    since: date | None = None
    until: date | None = None
    source: Literal["", "HISTORICAL", "OPERATIONAL", "LINKED", "UNLINKED"] = ""
    branch: str = ""
    brand: str = ""
    model: str = ""
    category: str = ""
    code: str = ""
    grain: Literal["day", "week", "month", "bimester", "year"] = "month"
    dimension: Literal[
        "code", "brand", "category", "model", "color", "material", "supplier", "size", "price"
    ] = "code"
    metric: Literal["units", "revenue", "margin"] = "units"
    a: int = 80
    b: int = 95
    page: int = Field(1, ge=1, le=1000000)
    size: int = Field(25, ge=1, le=500)
    idle: int = Field(0, ge=0, le=100000)
    critical: int = Field(1, ge=0)
    cutoffs: str = "30,60,90,180,365"
    window: Literal["30", "60", "90"] = "30"
    lead: int = Field(7, ge=0, le=365)
    review: int = Field(14, ge=0, le=365)
    safety: int = Field(1, ge=0, le=100000)
    pending: int = Field(0, ge=0, le=100000)
    pack: int = Field(1, ge=1, le=1000)
    verified: bool = False
    group: Literal[
        "code", "brand", "category","model", "color", "size", "material", "supplier", "price_band"
    ] = "code"
    sort: Literal[
        "", "stock", "suggested", "units", "coverage", "investment", "age", "days_since_sale"
    ] = ""
    desc: bool = True

    def options(self):
        q = self.model_dump()
        q["window"] = int(self.window)
        for k in ("branch", "brand", "model", "category", "code"):
            q[k] = clean(q[k])
        try:
            limits = [int(n) for n in self.cutoffs.split(",")]
        except ValueError:
            limits = []
        if not limits or len(limits) > 12 or limits != sorted(set(limits)) or limits[0] < 0:
            raise SaleError("Usa límites crecientes en días.")
        return dict(q, cutoffs=limits)


Params = Annotated[Options, Query()]


def route(name):
    def query(repo: Repo, options: Params):
        return report(repo, name, options.options())

    return query


for key in (
    "summary",
    "sales",
    "sales-trend",
    "top-products",
    "top-brands",
    "categories",
    "profitability",
    "inventory-aging",
    "abc",
    "data-quality",
):
    router.add_api_route("/analytics/" + key, route(key), methods=["GET"], name=key)
router.add_api_route(
    "/replenishment", route("replenishment"), methods=["GET"], name="replenishment"
)


@router.get("/replenishment/{code}")
def variant(code: str, repo: Repo, options: Params):
    return report(repo, "replenishment", dict(options.options(), code=code, group="code"))


class Export(BaseModel):
    report: Literal[
        "sales-trend",
        "top-products",
        "top-brands",
        "inventory",
        "inventory-aging",
        "replenishment",
        "abc",
        "profitability",
        "categories",
    ]
    format: Literal["xlsx", "csv"]
    filters: Options = Field(default_factory=Options)
    selection: dict[str, Annotated[int, Field(ge=0, le=1000000)]] = Field(
        default_factory=dict, max_length=5000
    )


@router.post("/analytics/export")
def export(data: Export, repo: Repo):
    q = data.filters.options()
    result = report(repo, data.report, q, True)
    content = render(result, q, data.format, data.selection)
    return Response(
        content,
        media_type="text/csv"
        if data.format == "csv"
        else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{data.report}.{data.format}"'},
    )


@router.get("/analytics/monthly")
def monthly(repo: Repo, year: int = Query(ge=1900,le=9999), branch: str = "",
            source: Literal["","HISTORICAL","OPERATIONAL"] = ""):
    from ....application.analytics.monthly import annual
    return annual(repo,year,clean(branch),source)
