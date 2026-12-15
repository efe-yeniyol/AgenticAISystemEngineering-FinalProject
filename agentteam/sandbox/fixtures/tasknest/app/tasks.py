"""In-memory task store used by the TaskNest API."""
from dataclasses import dataclass, field
from datetime import date
from typing import Optional


@dataclass
class Task:
    id: int
    title: str
    assignee: str
    due: Optional[date] = None
    done: bool = False
    tags: list = field(default_factory=list)


class TaskStore:
    def __init__(self):
        self._tasks: dict[int, Task] = {}
        self._next_id = 1

    def add(self, title: str, assignee: str, due: Optional[date] = None, tags=None) -> Task:
        if not title.strip():
            raise ValueError("title must not be empty")
        task = Task(self._next_id, title.strip(), assignee, due, False, list(tags or []))
        self._tasks[task.id] = task
        self._next_id += 1
        return task

    def get(self, task_id: int) -> Task:
        return self._tasks[task_id]

    def complete(self, task_id: int) -> Task:
        task = self._tasks[task_id]
        task.done = True
        return task

    def list(self, assignee: Optional[str] = None, include_done: bool = True) -> list[Task]:
        tasks = list(self._tasks.values())
        if assignee is not None:
            tasks = [t for t in tasks if t.assignee == assignee]
        if not include_done:
            tasks = [t for t in tasks if not t.done]
        return tasks
