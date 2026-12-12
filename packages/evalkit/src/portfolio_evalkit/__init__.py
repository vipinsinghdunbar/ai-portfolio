"""Evaluation datasets, runners, metrics and reports shared by all products."""

from portfolio_evalkit.agreement import (
    cohen_kappa,
    kappa_bootstrap_ci,
    pearson,
    position_bias_rate,
    weighted_kappa,
)
from portfolio_evalkit.dataset import EvalItem, LabelStatus, Split, dataset_sha256, load_jsonl
from portfolio_evalkit.judge import (
    CalibrationKey,
    JudgePrompt,
    JudgeResult,
    JudgeVerdict,
    LLMJudge,
    heuristic_judge,
)
from portfolio_evalkit.metrics import bootstrap_ci, mean
from portfolio_evalkit.report import Artefact, DataKind, ResultsBundle, build_report
from portfolio_evalkit.runner import EvalResult, evaluate, exact_match

__version__ = "0.0.0"

__all__ = [
    "Artefact",
    "CalibrationKey",
    "DataKind",
    "EvalItem",
    "EvalResult",
    "JudgePrompt",
    "JudgeResult",
    "JudgeVerdict",
    "LLMJudge",
    "LabelStatus",
    "ResultsBundle",
    "Split",
    "bootstrap_ci",
    "build_report",
    "cohen_kappa",
    "dataset_sha256",
    "evaluate",
    "exact_match",
    "heuristic_judge",
    "kappa_bootstrap_ci",
    "load_jsonl",
    "mean",
    "pearson",
    "position_bias_rate",
    "weighted_kappa",
]
