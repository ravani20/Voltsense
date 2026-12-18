def explain_model(model, feature_names):

    if not hasattr(model, "feature_importances_"):
        return {
            "available": False,
            "message": "This model does not expose feature importance."
        }

    importances = model.feature_importances_

    if len(importances) != len(feature_names):
        raise ValueError(
            "Feature names and importance values do not match."
        )

    results = [
        {
            "feature": name,
            "importance": round(float(value), 4)
        }
        for name, value in zip(feature_names, importances)
    ]

    results.sort(
        key=lambda item: item["importance"],
        reverse=True
    )

    return {
        "available": True,
        "method": "model_feature_importance",
        "feature_importance": results
    }
