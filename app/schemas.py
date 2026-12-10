"""Request and response models. Ranges come from the shared data contract in ml/schema.py."""

from pydantic import BaseModel, ConfigDict, Field, create_model

from ml.schema import FEATURES, limits

PatientAnswers = create_model(
    "PatientAnswers",
    __config__=ConfigDict(extra="forbid"),
    **{feature: (int, Field(ge=limits(feature)[0], le=limits(feature)[1])) for feature in FEATURES},
)

# Display bands for the probability; documented in README.md.
BANDS = ((0.2, "low"), (0.5, "medium"), (1.01, "high"))


def risk_band(probability):
    return next(band for upper, band in BANDS if probability < upper)


class Prediction(BaseModel):
    probability: float
    risk_band: str
    model_name: str
    model_version: str
