import math
import numpy as np


def prepare_model_input(
    input_data: dict,
    required_features: list[str]
):
    if not isinstance(input_data, dict):
        raise ValueError("Input data must be a dictionary.")

    if not required_features:
        raise ValueError("Required feature list cannot be empty.")

    missing_features = [
        feature
        for feature in required_features
        if feature not in input_data
    ]

    if missing_features:
        raise ValueError(
            f"Missing required features: {missing_features}"
        )

    values = []

    for feature in required_features:
        value = input_data[feature]

        if isinstance(value, bool):
            raise ValueError(
                f"Feature '{feature}' must be numeric, not boolean."
            )

        try:
            value = float(value)
        except (TypeError, ValueError):
            raise ValueError(
                f"Feature '{feature}' must be numeric."
            )

        if not math.isfinite(value):
            raise ValueError(
                f"Feature '{feature}' must be a finite number."
            )

        values.append(value)

    return np.array([values], dtype=float)
