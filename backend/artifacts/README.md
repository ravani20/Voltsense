# Model artifacts

Trained model binaries (`.joblib`, `.pkl`, checkpoints) and generated metadata belong here locally and must not be committed to Git by default. Keep reproducible training code, small model cards, evaluation summaries and model provenance in the repository. Never load model artifacts from untrusted sources: joblib/pickle deserialization can execute code.
