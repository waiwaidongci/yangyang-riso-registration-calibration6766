"""Input contract for 孔版印刷双色套准校正."""
from pydantic import BaseModel, ConfigDict, Field


SLUG = 'yangyang-riso-registration-calibration'
TITLE = '孔版印刷双色套准校正'
METHOD = '双输出岭回归'
TEAM = '相汀版画合印社三人孔版印刷组'
WORKFLOW = '双色第二次进纸前，印务员记录纸张含水、横向弯翘和拉纸速度。手动沿用上次窄幅纸的补偿会让套色错位，横纵向分次调导致重复试纸，超出进纸范围又很难提前识别。'
DOWNSTREAM = '交接第二色的横纵偏移估计、反向位移补偿及需要打套准靶的装台任务。'
RESOURCE = 'two-color-registration-runs'
SAMPLE_FILE = 'xiangting-two-color-targets-R19.csv'
MIN_ROWS = 35


class Observation(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False, strict=True)
    id: str = Field(min_length=1, max_length=48, pattern=r"^[A-Za-z0-9._-]+$")
    press: str = Field(min_length=1, max_length=32, pattern=r"^[A-Za-z0-9._-]+$")
    paper: str = Field(min_length=1, max_length=32, pattern=r"^[A-Za-z0-9._-]+$")
    stock_width_mm: float = Field(ge=100, le=450)
    moisture_pct: float = Field(ge=1, le=20)
    curl_mm: float = Field(ge=-12, le=12)
    feed_speed_ppm: float = Field(ge=20, le=175)
    temperature_c: float = Field(ge=10, le=42)
    print_deadline_hours: float = Field(ge=0, le=96)
    shift_x_mm: float = Field(ge=-10, le=10)
    shift_y_mm: float = Field(ge=-10, le=10)
    observed: int = Field(ge=0, le=1)


class Parameters(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)
    ridge_alpha: float = Field(0.65, ge=0.05, le=6)


def normalize(rows):
    identifiers = {row["id"] for row in rows}
    if len(identifiers) != len(rows):
        raise ValueError("Observation IDs must be unique within a batch.")
    return rows


RULE = {"metric": 'holdout_registration_radial_mae_mm', "operator": '<=', "threshold": 0.24,
        "success_action": 'queue_two_color_registration_adjustments', "fallback_action": 'reprint_registration_test_targets'}


def handoff(result):
    value = result["metrics"][RULE["metric"]]
    eligible = value <= RULE["threshold"]
    return {
        **RULE, "observed": value, "eligible": eligible,
        "action": RULE["success_action"] if eligible else RULE["fallback_action"],
        "review_ids": [row["id"] for row in result["records"] if row["review"]],
    }
