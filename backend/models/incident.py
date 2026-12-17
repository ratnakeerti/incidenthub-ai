
class Incident:

    allowed_severities = ("P1", "P2", "P3", "P4")

    def __init__(
        self,
        incident_id: int,
        title: str,
        severity: str
    ):
        self.incident_id = incident_id
        self.title = title
        self.severity = severity
        self._status = "OPEN"

    @property
    def status(self) -> str:
        return self._status

    @property
    def severity(self) -> str:
        return self._severity

    @severity.setter
    def severity(self, value: str) -> None:
        if not self.is_valid_severity(value):
            raise ValueError("Invalid severity")

        self._severity = value

    def resolve(self) -> None:
        if self._status != "OPEN":
            raise ValueError("Incident is not open")

        self._status = "RESOLVED"

    def reopen(self) -> None:
        if self._status != "RESOLVED":
            raise ValueError("Incident is not resolved")

        self._status = "OPEN"

    def get_details(self) -> dict:
        return {
            "id": self.incident_id,
            "title": self.title,
            "severity": self.severity,
            "status": self.status
        }

    @classmethod
    def is_valid_severity(cls, severity: str) -> bool:
        return severity in cls.allowed_severities

    @classmethod
    def from_dict(cls, data: dict):
        return cls(
            data["id"],
            data["title"],
            data["severity"]
        )

    @staticmethod
    def is_critical(severity: str) -> bool:
        return severity == "P1"

    