
from backend.models.incident import Incident


class InfrastructureIncident(Incident):

    def __init__(self, incident_id, title,
                 severity, resource_name):
        super().__init__(incident_id, title, severity)
        self.resource_name = resource_name

    def get_details(self) -> dict:
        details = super().get_details()
        details["resource_name"] = self.resource_name
        return details


class ApplicationIncident(Incident):

    def __init__(self, incident_id, title,
                 severity, service_name):
        super().__init__(incident_id, title, severity)
        self.service_name = service_name

    def get_details(self) -> dict:
        details = super().get_details()
        details["service_name"] = self.service_name
        return details


class SecurityIncident(Incident):

    def __init__(self, incident_id, title,
                 severity, threat_type):
        super().__init__(incident_id, title, severity)
        self.threat_type = threat_type

    def get_details(self) -> dict:
        details = super().get_details()
        details["threat_type"] = self.threat_type
        return details
