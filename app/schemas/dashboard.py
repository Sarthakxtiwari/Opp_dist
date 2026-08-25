import uuid

from pydantic import BaseModel


class DashboardOpportunity(BaseModel):
    opportunity_id: uuid.UUID
    opportunity_name: str
    revenue: float
    win_probability: float


class TerritoryMetric(BaseModel):
    territory_id: uuid.UUID
    territory_code: str
    territory_name: str
    reps: int
    opps_with_revenue: int
    avg_commission: float
    variance_commission: float
    std_dev_commission: float
    spread_pct: float


class DashboardRep(BaseModel):
    id: uuid.UUID
    name: str
    username: str
    territory_id: uuid.UUID
    territory_code: str
    is_active: bool
    actual_commission: float
    opportunities: list[DashboardOpportunity]


class AdminDashboardResponse(BaseModel):
    territories: list[TerritoryMetric]
    reps: list[DashboardRep]


class RepDashboardResponse(BaseModel):
    rep_id: uuid.UUID
    rep_name: str
    territory_id: uuid.UUID
    territory_code: str
    actual_commission: float
    territory_avg_commission: float
    territory_variance_commission: float
    territory_std_dev_commission: float
    territory_spread_pct: float
    opportunities: list[DashboardOpportunity]
