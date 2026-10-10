"""Paths, pickle-safe conformal callbacks, and calibrated model bundles."""
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
import gzip
import os
import pickle
import platform
import tempfile

import numpy as np
import pandas as pd

MODEL_DIR = Path(__file__).resolve().parent / "models"


def mondrian_label(instance):
    return instance[1]


def median_p_values(values):
    return np.median(values, axis=2)


def conformal_metadata(frame, features, training_scope, model_params,
                       cv_n_splits=5, acp_model_count=25):
    """Describe the fitting inputs and fixed ensemble configuration for reuse."""
    columns = list(dict.fromkeys(
        [c for c in ("inchi", "smiles", "split") if c in frame]
        + list(features) + ["BBB_numeric", "murcko_scaffold_grouped"]
    ))
    fingerprint = sha256(pd.util.hash_pandas_object(
        frame[columns], index=False
    ).to_numpy().tobytes()).hexdigest()
    return {
        "format_version": 1,
        "training_scope": training_scope,
        "training_rows": len(frame),
        "training_data_sha256": fingerprint,
        "features": list(features),
        "class_mapping": {"0": "BBB-", "1": "BBB+"},
        "random_forest": dict(model_params),
        "cv": {"n_splits": cv_n_splits, "random_state": 42, "shuffle": True,
               "group_column": "murcko_scaffold_grouped"},
        "acp": {"n_models_per_fold": acp_model_count, "calibration_portion": 0.3,
                "condition": "Mondrian by class", "within_fold_aggregation": "median",
                "between_fold_aggregation": "mean", "smoothing": True,
                "training_seed": 42, "smote": False},
        "preprocessing": {
            "training": "Precomputed cns_db_split_descriptors.tsv columns in saved feature order.",
            "application": "utils.get_chembl_small_molecules_with_descriptors: "
                           "exclude missing logD/logP; fill remaining missing values with zero.",
        },
        "versions": {"python": platform.python_version(), **{
            package: version(package) for package in
            ("numpy", "pandas", "scikit-learn", "nonconformist", "rdkit", "molfeat")
        }},
    }


def save_conformal_model(ensemble, path, metadata):
    """Persist fitted predictors, calibration scores and prediction RNG state."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    bundle = {"ensemble": ensemble, "metadata": metadata,
              "prediction_random_state": np.random.get_state(),
              "created_at": datetime.now(timezone.utc).isoformat()}
    # Replace only after serialization succeeds, preserving an existing artifact.
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as file:
        temporary = Path(file.name)
        try:
            if path.suffix == ".gz":
                with gzip.GzipFile(fileobj=file, mode="wb", compresslevel=3) as compressed:
                    pickle.dump(bundle, compressed, protocol=pickle.HIGHEST_PROTOCOL)
            else:
                pickle.dump(bundle, file, protocol=pickle.HIGHEST_PROTOCOL)
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
    os.replace(temporary, path)
    return path


def load_conformal_model(path, expected_metadata=None, restore_random_state=False):
    """Load a trusted local bundle; optionally validate inputs and restore smoothing RNG."""
    path = Path(path)
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rb") as file:
        bundle = pickle.load(file)
    if expected_metadata is not None and bundle["metadata"] != expected_metadata:
        raise ValueError("Saved conformal model inputs, settings or versions differ from this run.")
    if restore_random_state:
        np.random.set_state(bundle["prediction_random_state"])
    return bundle
