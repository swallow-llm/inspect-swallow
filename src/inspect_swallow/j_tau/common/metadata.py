from pydantic import BaseModel

from inspect_swallow.j_tau.data_model.tasks import Task


class Tau2MetaData(BaseModel):
    instance: str
    task: Task
