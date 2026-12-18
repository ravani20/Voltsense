from app.ml.loaders.model_loader import load_model
from app.ml.preprocessing.preprocessor import prepare_model_input


def run_inference(
    artifact_path: str,
    input_data: dict,
    required_features: list[str]
):
    model = load_model(artifact_path)

    prepared_input = prepare_model_input(
        input_data,
        required_features
    )

    if not hasattr(model, "predict"):
        raise TypeError("Loaded model does not support prediction.")

    prediction = model.predict(prepared_input)

    return {
        "prediction": prediction.tolist(),
        "model_artifact": artifact_path,
        "features_used": required_features,
        "inference_method": "trained_ml_model"
    }
