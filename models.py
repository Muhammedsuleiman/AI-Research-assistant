"""Research project domain model."""
from datetime import datetime, timezone
from uuid import uuid4


class ResearchProject:
    def __init__(
        self,
        title: str,
        topic: str,
        description: str,
        project_id: str | None = None,
        status: str = "Active",
        created_at: str | None = None,
    ):
        for name, value in (
            ("title", title),
            ("topic", topic),
            ("description", description),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} is required.")

        self.title: str = title.strip()
        self.topic: str = topic.strip()
        self.description: str = description.strip()
        self.id: str = str(uuid4()) if project_id is None else project_id
        self.status: str = status
        self.created_at: str = (
            datetime.now(timezone.utc).isoformat()
            if created_at is None
            else created_at
        )

    def to_dict(self) -> dict[str, str]:
        return {
            "id": self.id,
            "title": self.title,
            "topic": self.topic,
            "description": self.description,
            "status": self.status,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, str]):
        return cls(
            data["title"],
            data["topic"],
            data["description"],
            data["id"],
            data["status"],
            data["created_at"],
        )

    def display(self):
        for key, value in self.to_dict().items():
            print(f"{key}: {value}")
