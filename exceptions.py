"""Custom exceptions for the IP Detector application."""


class ApiError(Exception):
    """Raised when an external API request or response fails."""


class ConfigurationError(Exception):
    """Raised when application configuration is missing or invalid."""
