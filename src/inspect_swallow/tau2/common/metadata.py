from pydantic import BaseModel

from inspect_swallow.tau2.data_model.tasks import Task


class Tau2MetaData(BaseModel):
    instance: str
    task: Task
