"""Shared inputs and evaluation routines for notebooks 07, 07a and 07b.

Importing this module does not fit models, run notebooks, or call compound services.
Frozen classifier settings live in classification_settings.json.
"""
from pathlib import Path
import json

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from twinning import twinning
from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier, ExtraTreesClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.feature_selection import mutual_info_classif
from sklearn.model_selection import cross_validate, StratifiedGroupKFold
from sklearn.metrics import (precision_recall_curve, auc, roc_auc_score,
    balanced_accuracy_score, accuracy_score, f1_score, precision_score,
    recall_score, confusion_matrix, classification_report)
from xgboost import XGBClassifier
from threadpoolctl import threadpool_limits
from model_artifacts import mondrian_label, median_p_values

DATA_DIR = Path(__file__).resolve().parent
FIGURE_DIR = DATA_DIR / "figures"
SETTINGS_PATH = DATA_DIR / "classification_settings.json"


def load_classification_settings():
    return json.loads(SETTINGS_PATH.read_text())


FROZEN_RF_PARAMS = load_classification_settings()["random_forest"]
DEVELOPMENT_SPLIT_PARAMS = {"r": 5, "u1": 42}


def load_classification_data(path=None):
    frame = pd.read_csv(DATA_DIR / "cns_db_split_descriptors.tsv" if path is None else path, sep="\t")
    frame["BBB_numeric"] = frame["BBB+/BBB-"].map({"BBB+": 1, "BBB-": 0})
    if frame["BBB_numeric"].isna().any():
        raise ValueError("Unexpected or missing BBB labels in the classification data.")
    train = frame.loc[frame.split == "training"].copy().reset_index(drop=True)
    test = frame.loc[frame.split == "test"].copy().reset_index(drop=True)
    if set(train.inchi) & set(test.inchi):
        raise ValueError("A compound is present in both outer partitions.")
    return frame, train, test


def training_feature_frames(train):
    columns = [c for c in train if c.startswith(("desc2D", "chemaxon", "ecfp", "maccs"))
               and c != "pka_b_imputed"]
    all_features = train[columns]
    descriptors = all_features[[c for c in columns if c.startswith(("desc2D", "chemaxon"))]]
    ecfp = all_features[[c for c in columns if c.startswith("ecfp")]]
    maccs = all_features[[c for c in columns if c.startswith("maccs")]]
    return all_features, descriptors, ecfp, maccs


def classification_features(frame):
    features = load_classification_settings()["features"]
    missing = set(features) - set(frame.columns)
    if missing:
        raise ValueError(f"Missing frozen classifier features: {sorted(missing)}")
    return list(features)


def make_development_split(train, features):
    """Withhold scaffold groups using the shared Twinning split controls."""
    group_means = train[features + ["murcko_scaffold_grouped"]].groupby("murcko_scaffold_grouped").mean()
    validation_groups = set(group_means.index[twinning.twin(group_means.to_numpy(), **DEVELOPMENT_SPLIT_PARAMS)])
    mask = train.murcko_scaffold_grouped.isin(validation_groups)
    fitting, validation = train.loc[~mask].copy(), train.loc[mask].copy()
    if fitting.empty or validation.empty:
        raise ValueError("Development split produced an empty partition.")
    return fitting, validation


def pr_auc_score(y_true, probas_pred):
    precision, recall, _ = precision_recall_curve(y_true=y_true, y_score=probas_pred)
    return auc(recall, precision)

CNS_MPO_FEATURES = ['desc2D_TPSA', 'desc2D_MolWt', 'desc2D_NumHDonors', 'chemaxon_logp', 'chemaxon_logd', 'chemaxon_pka_b']

SIMPLE_FILTERED_FEATURES = [
    'desc2D_TPSA',
    'desc2D_NumHDonors',
    'desc2D_MolWt',
    'chemaxon_logp',
    'chemaxon_logd',
    'chemaxon_pka_b',
    'desc2D_NumHAcceptors',
    'desc2D_HeavyAtomCount',
    'desc2D_MinPartialCharge',
    'desc2D_MaxPartialCharge',
    'desc2D_qed',
    'desc2D_MinEStateIndex',
    'desc2D_HallKierAlpha',
    'desc2D_Kappa3',
    'desc2D_Ipc',
    'desc2D_FractionCSP3',
    'desc2D_MinAbsEStateIndex',
    'desc2D_MaxAbsEStateIndex',
    'desc2D_NumRotatableBonds',
    'desc2D_NumAliphaticHeterocycles',
    'desc2D_NumSaturatedCarbocycles',
    'desc2D_BalabanJ',
    'desc2D_NumSpiroAtoms',
    'desc2D_NumAtomStereoCenters',
    'desc2D_NumBridgeheadAtoms',
    'desc2D_NumUnspecifiedAtomStereoCenters',
    'desc2D_NumRadicalElectrons',
    'desc2D_SPS',
]
EXTENDED_FILTERED_FEATURES = SIMPLE_FILTERED_FEATURES + [
    'desc2D_SMR_VSA1',
    'desc2D_SMR_VSA10',
    'desc2D_SlogP_VSA2',
    'desc2D_PEOE_VSA10',
    'desc2D_VSA_EState3',
    'desc2D_SlogP_VSA3',
    'desc2D_SMR_VSA5',
    'desc2D_EState_VSA4',
    'desc2D_EState_VSA2',
    'desc2D_PEOE_VSA8',
    'desc2D_VSA_EState2',
    'desc2D_EState_VSA9',
    'desc2D_PEOE_VSA9',
    'desc2D_PEOE_VSA6',
    'desc2D_EState_VSA3',
    'desc2D_EState_VSA8',
    'desc2D_SMR_VSA6',
    'desc2D_SlogP_VSA1',
    'desc2D_EState_VSA5',
    'desc2D_VSA_EState9',
    'desc2D_EState_VSA6',
    'desc2D_VSA_EState5',
    'desc2D_PEOE_VSA7',
    'desc2D_fr_COO2',
    'desc2D_VSA_EState4',
    'desc2D_SMR_VSA3',
    'desc2D_VSA_EState1',
    'desc2D_VSA_EState7',
    'desc2D_PEOE_VSA14',
    'desc2D_SMR_VSA4',
    'desc2D_PEOE_VSA11',
    'desc2D_PEOE_VSA3',
    'desc2D_SlogP_VSA10',
    'desc2D_fr_halogen',
    'desc2D_PEOE_VSA13',
    'desc2D_Alerts',
    'desc2D_EState_VSA7',
    'desc2D_PEOE_VSA4',
    'desc2D_PEOE_VSA5',
    'desc2D_fr_sulfide',
    'desc2D_fr_para_hydroxylation',
    'desc2D_PEOE_VSA12',
    'desc2D_fr_ketone_Topliss',
    'desc2D_fr_Ar_OH',
    'desc2D_fr_N_O',
    'desc2D_fr_allylic_oxid',
    'desc2D_fr_lactam',
    'desc2D_fr_aldehyde',
    'desc2D_VSA_EState8',
    'desc2D_fr_sulfone',
    'desc2D_fr_Al_OH_noTert',
    'desc2D_fr_epoxide',
    'desc2D_fr_thiazole',
    'desc2D_SlogP_VSA8',
    'desc2D_SlogP_VSA11',
    'desc2D_fr_NH1',
    'desc2D_EState_VSA11',
    'desc2D_fr_NH2',
    'desc2D_fr_pyridine',
    'desc2D_fr_quatN',
    'desc2D_fr_azo',
    'desc2D_fr_isothiocyan',
    'desc2D_fr_nitro_arom_nonortho',
    'desc2D_fr_Ndealkylation2',
    'desc2D_fr_barbitur',
    'desc2D_fr_sulfonamd',
    'desc2D_fr_nitroso',
    'desc2D_fr_methoxy',
    'desc2D_fr_aniline',
    'desc2D_fr_urea',
    'desc2D_fr_diazo',
    'desc2D_fr_phos_ester',
    'desc2D_fr_ether',
    'desc2D_fr_SH',
    'desc2D_fr_aryl_methyl',
    'desc2D_fr_isocyan',
    'desc2D_fr_prisulfonamd',
    'desc2D_fr_azide',
    'desc2D_SlogP_VSA9',
    'desc2D_fr_piperdine',
    'desc2D_fr_imidazole',
    'desc2D_fr_priamide',
    'desc2D_fr_ArN',
    'desc2D_fr_amidine',
    'desc2D_fr_Ndealkylation1',
    'desc2D_fr_oxime',
    'desc2D_fr_morpholine',
    'desc2D_fr_benzodiazepine',
    'desc2D_fr_Imine',
    'desc2D_fr_guanido',
    'desc2D_fr_alkyl_carbamate',
    'desc2D_fr_bicyclic',
    'desc2D_fr_tetrazole',
    'desc2D_fr_dihydropyridine',
    'desc2D_fr_ester',
    'desc2D_fr_unbrch_alkane',
    'desc2D_SMR_VSA8',
    'desc2D_fr_thiophene',
    'desc2D_SlogP_VSA7',
    'desc2D_fr_thiocyan',
    'desc2D_fr_nitro',
    'desc2D_fr_term_acetylene',
    'desc2D_fr_Ar_COO',
    'desc2D_fr_hdrzine',
    'desc2D_fr_hdrzone',
    'desc2D_fr_piperzine',
    'desc2D_fr_NH0',
    'desc2D_fr_HOCCN',
    'desc2D_fr_lactone',
    'desc2D_fr_C_S',
    'desc2D_fr_oxazole',
    'desc2D_fr_furan',
    'desc2D_Chi4n',
    'desc2D_FpDensityMorgan1',
    'desc2D_FpDensityMorgan3',
    'desc2D_SMR_VSA7',
    'desc2D_SlogP_VSA12',
    'desc2D_SlogP_VSA4',
    'desc2D_fr_Ar_N',
    'desc2D_fr_Nhpyrrole',
    'desc2D_fr_amide',
    'desc2D_fr_imide',
    'desc2D_fr_nitrile',
]
def get_correlated_features(_df, feature, threshold=0.9):
    cor_mtx = _df.corr()
    correlated = []
    for c in list(cor_mtx.columns):
        if c != feature:
            c_a = abs(cor_mtx.loc[feature, c])
            if c_a > threshold:
                # print(c, feature, c_a)
                correlated.append(c)
    return correlated

def get_feature_rank_mutual_information(X, y):
    mutual_info_scores = mutual_info_classif(X, y, random_state=42)
    mutual_info_scores_series = pd.Series(mutual_info_scores, index=X.columns)
    return mutual_info_scores_series.sort_values(ascending=False)

@threadpool_limits.wrap(limits=1, user_api="openmp")
def get_feature_rank_xgboost_classification(X, y):
    model = XGBClassifier(random_state=42)
    model.fit(X, y)
    return pd.Series(model.feature_importances_, index=X.columns).sort_values(ascending=False)

def evaluate_train(model, X_train, X_groups, y_train):
    return cross_validate(
        model, X_train, y_train,
        groups=X_groups,
        scoring=["roc_auc", "balanced_accuracy", "precision", "recall", "accuracy", "f1"],
        cv=StratifiedGroupKFold(5, shuffle=True, random_state=42),
        verbose=1,
        return_indices=True
    )

def evaluate_test(_model, X_test, y_test):
    y_pred = _model.predict(X_test)
    y_prob = _model.predict_proba(X_test)[:, 1]  # Probabilities for the positive class
    return {
        "roc_auc": roc_auc_score(y_test, y_prob),
        "pr_auc": pr_auc_score(y_test, y_prob),
        "balanced_accuracy": balanced_accuracy_score(y_test, y_pred),
        "accuracy": accuracy_score(y_test, y_pred),
    }

def display_test_evaluation(_model, X_test, y_test):
    y_pred = _model.predict(X_test)
    y_prob = _model.predict_proba(X_test)[:, 1]  # Probabilities for the positive class

    roc_auc = roc_auc_score(y_test, y_prob)
    pr_auc = pr_auc_score(y_test, y_prob)
    f1 = f1_score(y_test, y_pred)
    precision = precision_score(y_test, y_pred)
    recall = recall_score(y_test, y_pred)
    accuracy = accuracy_score(y_test, y_pred)
    balanced_acc = balanced_accuracy_score(y_test, y_pred)

    conf_matrix = confusion_matrix(y_test, y_pred)
    class_report = classification_report(y_test, y_pred)
    
    print(_model.__class__.__name__)
    print(f"ROC AUC: {roc_auc:.2f}")
    print(f"PR AUC: {pr_auc:.2f}")
    print(f"F1 Score: {f1:.2f}")
    
    print(f"Precision: {precision:.2f}")
    print(f"Recall: {recall:.2f}")
    
    print(f"Accuracy: {accuracy:.2f}")
    print(f"Balanced Accuracy: {balanced_acc:.2f}")
    
    print("Confusion Matrix:")
    print(conf_matrix)
    print("Classification Report:")
    print(class_report)

def summarise_candidate_cv(result):
    # sklearn's "test_*" keys mean validation folds inside df_train, not df_test.
    roc_auc = pd.Series(result["test_roc_auc"])
    balanced_accuracy = pd.Series(result["test_balanced_accuracy"])
    return {
        "cv_roc_auc_mean": roc_auc.mean(),
        "cv_roc_auc_std": roc_auc.std(ddof=1),
        "cv_b_acc_mean": balanced_accuracy.mean(),
        "cv_b_acc_std": balanced_accuracy.std(ddof=1),
    }

_feature_index = ['CNS MPO', 'ECFP-count', "MACCS", "2D Simple", "2D Extended", "2D Simple + MACCS", "2D Extended + MACCS", "2D Extended + MACCS + ECFP-count"]

def candidate_result_pivot(results, metric):
    return (
        results.pivot(index='feature_set', columns='model', values=metric)
        .reindex(index=_feature_index)
        .rename(columns={
            "RandomForestClassifier": "Random Forest",
            "XGBClassifier": "XGBoost",
            "ExtraTreesClassifier": "Extra Trees",
            "LogisticRegression": "Logistic Regression",
        })[["Extra Trees", "XGBoost", "Random Forest", "Logistic Regression"]]
    )

def render_table_as_figure(dataframe, col_max, overall_max, title, std_frame=None):
    fig, ax = plt.subplots(figsize=(12, 4), facecolor="white")
    ax.set_facecolor("white")
    ax.axis('off')
    cell_text = dataframe.round(3).to_numpy().tolist()
    if std_frame is not None:
        cell_text = [
            [f"{dataframe.iloc[i, j]:.3f} ± {std_frame.iloc[i, j]:.3f}"
             for j in range(dataframe.shape[1])]
            for i in range(dataframe.shape[0])
        ]
    table = ax.table(
        cellText=cell_text, rowLabels=dataframe.index,
        colLabels=dataframe.columns, cellLoc='center', loc='center'
    )
    table.auto_set_font_size(False)
    table.set_fontsize(10)
    table.scale(1.0, 1.5)
    table.auto_set_column_width(col=list(range(-1, dataframe.shape[1])))
    for (i, j), cell in table.get_celld().items():
        # Pin every cell, including headers and row labels, independently of the active style.
        cell.set_facecolor("white")
        cell.set_edgecolor("black")
        cell.set_text_props(color="black")
        if i == 0 or j == -1:
            cell.set_text_props(weight='bold')
            continue
        value = dataframe.iloc[i - 1, j]
        if col_max is not None and value == col_max.iloc[j]:
            cell.set_text_props(weight='bold')
        if overall_max is not None and value == overall_max:
            cell.set_text_props(weight='bold', color='red')
    ax.set_title(title, pad=12, fontsize=12, color="black")
    plt.tight_layout()


def candidate_models():
    return [LogisticRegression(max_iter=1000, random_state=42, solver="liblinear"),
            XGBClassifier(random_state=42), RandomForestClassifier(random_state=42),
            ExtraTreesClassifier(random_state=42)]


def candidate_feature_sets(train):
    _, _, ecfp, maccs = training_feature_frames(train)
    return [("CNS MPO", list(CNS_MPO_FEATURES)),
            ("2D Simple", list(SIMPLE_FILTERED_FEATURES)),
            ("2D Extended", list(EXTENDED_FILTERED_FEATURES)),
            ("MACCS", list(maccs)), ("ECFP-count", list(ecfp)),
            ("2D Simple + MACCS", SIMPLE_FILTERED_FEATURES + list(maccs)),
            ("2D Extended + MACCS", EXTENDED_FILTERED_FEATURES + list(maccs)),
            ("2D Extended + MACCS + ECFP-count", EXTENDED_FILTERED_FEATURES + list(maccs) + list(ecfp))]

def predict_conformal_p_values(cp_model_or_ensemble, X):
    # Predict once per cohort, then reuse p-values across thresholds.
    mods = [cp_model_or_ensemble] if type(cp_model_or_ensemble) != list else cp_model_or_ensemble
    p_vals = []
    for mod in mods:
        p_vals.append(mod.predict(X))
    return np.mean(p_vals, axis=0)

def evaluate_conformal_predictor(p_vals, y_true, significance):
    pred_0 = p_vals[:, 0] >= significance
    pred_1 = p_vals[:, 1] >= significance
    assert len(pred_0) == len(y_true), f"Mismatch between #of predicted {len(pred_0)} and true {len(y_true)}"
    efficient = pred_0 ^ pred_1  # Only values classified 
    
    validity = (sum(pred_0 & (y_true == 0)) + sum(pred_1 & (y_true == 1))) / len(y_true)
    validity_0 = sum(pred_0 & (y_true == 0)) / sum(y_true == 0)
    validity_1 = sum(pred_1 & (y_true == 1)) / sum(y_true == 1)
        
    accuracy = (sum(pred_0 & ~pred_1 & (y_true == 0)) + sum(pred_1 & ~pred_0 & (y_true == 1))) / len(y_true)
    accuracy_0 = sum(pred_0 & ~pred_1 & (y_true == 0)) / sum(y_true == 0)
    accuracy_1 = sum(pred_1 & ~pred_0 & (y_true == 1)) / sum(y_true == 1)
    
    # Is it an acceptable name?
    effective_accuracy = (sum(pred_0 & ~pred_1 & (y_true == 0)) + sum(pred_1 & ~pred_0 & (y_true == 1))) / sum(efficient) if sum(efficient) > 0 else 0
    effective_accuracy_0 = sum(pred_0 & ~pred_1 & (y_true == 0)) / sum(efficient & (y_true == 0)) if sum(efficient & (y_true == 0)) > 0 else 0
    effective_accuracy_1 = sum(pred_1 & ~pred_0 & (y_true == 1)) / sum(efficient & (y_true == 1)) if sum(efficient & (y_true == 1)) > 0 else 0 
    
    return{    
        "# pred 0": sum(pred_0),
        "# pred 1": sum(pred_1),
        "# efficient": sum(efficient),
        "# inefficient": len(y_true) - sum(efficient), 
        "efficiency": sum(efficient) / len(y_true),
        "validity": validity,
        "validity_0": validity_0,
        "validity_1": validity_1,
        "balanced_validity": (validity_0 + validity_1) / 2,
        "error": 1-validity,
        "error_0": 1- validity_0,
        "error_1": 1 - validity_1,
        "balanced_error": 1-(validity_0 + validity_1) / 2,
        "accuracy": accuracy,
        "accuracy_0": accuracy_0,
        "accuracy_1": accuracy_1,
        "balanced_accuracy": (accuracy_0 + accuracy_1) / 2,
        "effective_accuracy": effective_accuracy,
        "effective_accuracy_0": effective_accuracy_0,
        "effective_accuracy_1": effective_accuracy_1,
        "balanced_effective_accuracy": (effective_accuracy_0 + effective_accuracy_1) / 2,
    }

def plot_conformal_predictor_evaluation(_df, title, ax=None):
    if not ax:
        _, ax = plt.subplots(1, 1, figsize=[5, 4])
    efficiency_auc = auc(_df["significance"], _df["efficiency"])
    sns.lineplot(_df, x="significance", y="efficiency", ax=ax, label=f"Efficiency | AUC: {efficiency_auc:.3f}")
    
    error_auc = auc(_df["significance"], _df["error"])
    sns.lineplot(_df, x="significance", y="error", ax=ax, label=f"Error | AUC: {error_auc:.3f}")
    
    balanced_accuracy_auc = auc(_df["significance"], _df["balanced_accuracy"])
    sns.lineplot(_df, x="significance", y="balanced_accuracy", ax=ax, label=f"Balanced Accuracy | AUC: {balanced_accuracy_auc:.3f}")
    ax.plot([0, 1], [0, 1], color='black', lw=1, linestyle='--')
    ax.legend(loc="lower center")
    
    ax.set_ylim([0, 1])
    ax.set_xlim([0, 1])
    ax.grid(False)
    ax.set_xlabel("Significance")
    ax.set_ylabel("Efficiency | Error | Accuracy")
    ax.set_title(title)

# Ensemble approach retained from the original notebook, inspired by
# https://jcheminf.biomedcentral.com/articles/10.1186/s13321-020-00422-x
# Conformal activity prediction reference:
# https://jcheminf.biomedcentral.com/articles/10.1186/s13321-018-0325-4
def train_acp_cv(data_X, class_y, data_groups, acp_model_count, normaliser_model=None, acp_option=None, cv_n_splits=5, model_params=None):
    from nonconformist.icp import IcpClassifier
    from nonconformist.nc import InverseProbabilityErrFunc, NcFactory
    from nonconformist.acp import AggregatedCp, RandomSubSampler
    base_model = RandomForestClassifier(**(FROZEN_RF_PARAMS if model_params is None else model_params))
    if acp_option is None:
        acp_option = RandomSubSampler(calibration_portion=0.3)
 
    kf = StratifiedGroupKFold(n_splits=cv_n_splits, random_state=42, shuffle=True)
    acps_cv = []
    
    for i, (train_index, test_index) in enumerate(kf.split(data_X, class_y, data_groups)):
        print(f"Fold {i}, #training: {len(train_index)}, #test {len(test_index)}")
        X_train, X_test = data_X[train_index], data_X[test_index]
        y_train, y_test = class_y[train_index], class_y[test_index]
        
        mod = clone(base_model)
        nc = NcFactory.create_nc(mod, err_func=InverseProbabilityErrFunc(), normalizer_model=normaliser_model)
        icp = IcpClassifier(nc, condition=mondrian_label)
        acp = AggregatedCp(n_models=acp_model_count, predictor=icp, sampler=acp_option,
                           aggregation_func=median_p_values)
        acp.fit(X_train, y_train)
        
        acps_cv.append(acp)
    
    return acps_cv
