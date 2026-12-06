from dataclasses import dataclass, field
import time


@dataclass
class Note:
    title: str
    body: str
    tags: list = field(default_factory=list)
    id: int = 0
    updated: float = field(default_factory=time.time)

    def words(self):
        return f"{self.title} {self.body} {' '.join(self.tags)}"
