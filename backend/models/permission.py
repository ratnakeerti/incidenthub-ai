
from enum import Enum


class Permission(str, Enum):

    INCIDENT_READ = "incident:read"

    INCIDENT_CREATE = "incident:create"

    INCIDENT_UPDATE = "incident:update"

    INCIDENT_DELETE = "incident:delete"

    INCIDENT_ANALYZE = "incident:analyze"

    USER_MANAGE = "user:manage"
