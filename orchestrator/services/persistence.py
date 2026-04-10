from __future__ import annotations

from pathlib import Path

from ..models.case import CaseModel
from ..models.deployment_context import DeploymentContextModel
from ..models.result import ResultModel
from ..models.run import RunModel
from ..utils.json_io import load_json_dict, write_json
from ..utils.yaml_io import read_yaml, write_yaml


def load_case(path: str | Path) -> CaseModel:
    return CaseModel.from_dict(load_json_dict(path))


def save_case(path: str | Path, case: CaseModel) -> None:
    write_json(path, case.to_dict())


def load_run(path: str | Path) -> RunModel:
    return RunModel.from_dict(load_json_dict(path))


def save_run(path: str | Path, run: RunModel) -> None:
    write_json(path, run.to_dict())


def load_result(path: str | Path) -> ResultModel:
    return ResultModel.from_dict(load_json_dict(path))


def save_result(path: str | Path, result: ResultModel) -> None:
    write_json(path, result.to_dict())


def load_deployment_context(path: str | Path) -> DeploymentContextModel:
    data = read_yaml(path) or {}
    if not isinstance(data, dict):
        raise TypeError(f"Expected YAML object at {path}")
    return DeploymentContextModel.from_dict(data)


def save_deployment_context(path: str | Path, context: DeploymentContextModel) -> None:
    write_yaml(path, context.to_dict())
