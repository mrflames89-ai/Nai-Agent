"""Exceptions for the NAI Sesame adapter."""


class SesameError(Exception):
    """Base class for Sesame adapter errors."""


class SesameNotVerifiedError(SesameError):
    """Raised when speech generation is requested before SESAME-03 passes."""


class SesameConfigurationError(SesameError):
    """Raised for invalid adapter configuration."""


class SesameGenerationError(SesameError):
    """Raised when an installed Sesame engine fails to generate audio."""
