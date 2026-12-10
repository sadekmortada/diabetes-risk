"""The data contract: the 21 survey answers the model uses, their allowed ranges and the label."""

BINARY = (
    "HighBP", "HighChol", "CholCheck", "Smoker", "Stroke", "HeartDiseaseorAttack",
    "PhysActivity", "Fruits", "Veggies", "HvyAlcoholConsump", "AnyHealthcare",
    "NoDocbcCost", "DiffWalk", "Sex",
)

# Inclusive (min, max) for the non-binary answers, from the UCI codebook.
RANGES = {
    "BMI": (10, 100),
    "GenHlth": (1, 5),
    "MentHlth": (0, 30),
    "PhysHlth": (0, 30),
    "Age": (1, 13),
    "Education": (1, 6),
    "Income": (1, 8),
}

FEATURES = (
    "HighBP", "HighChol", "CholCheck", "BMI", "Smoker", "Stroke", "HeartDiseaseorAttack",
    "PhysActivity", "Fruits", "Veggies", "HvyAlcoholConsump", "AnyHealthcare", "NoDocbcCost",
    "GenHlth", "MentHlth", "PhysHlth", "DiffWalk", "Sex", "Age", "Education", "Income",
)
LABEL = "Diabetes_binary"
ROW_ID = "source_row"
COLUMNS = (ROW_ID, *FEATURES, LABEL)

# Answers with few distinct values are profiled as categories when monitoring drift.
CATEGORICAL = (*BINARY, "GenHlth", "Age", "Education", "Income")


def limits(feature):
    return (0, 1) if feature in BINARY else RANGES[feature]
