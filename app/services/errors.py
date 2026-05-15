class ServiceError(Exception):
    """Base service-layer error."""


class ConfigurationError(ServiceError):
    """Raised when required third-party configuration is missing."""


class DocumentProcessingError(ServiceError):
    """Raised when ingestion or retrieval cannot continue."""


class VoiceSessionError(ServiceError):
    """Raised when a voice session cannot be created or used."""
