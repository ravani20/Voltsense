from pathlib import Path
import joblib


ARTIFACTS_DIR = Path(__file__).resolve().parents[3] / "artifacts"


def load_model(artifact_path: str):

    if not artifact_path:
        raise ValueError("Model artifact path cannot be empty.")

    artifacts_root = ARTIFACTS_DIR.resolve()
    model_path = (artifacts_root / artifact_path).resolve()

    if not model_path.is_relative_to(artifacts_root):
        raise ValueError("Model path must remain inside the artifacts directory.")

    if model_path.suffix not in {".joblib", ".pkl"}:
        raise ValueError("Only .joblib and .pkl model files are supported.")

    if not model_path.is_file():
        raise FileNotFoundError(
            f"Model artifact not found: {model_path}"
        )

    return joblib.load(model_path)
