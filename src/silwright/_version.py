"""Read the version from Silwright's installed package metadata."""

from importlib.metadata import PackageNotFoundError, version


def silwright_version() -> str | None:
    """Return the installed version if package metadata is available."""
    try:
        return version("silwright")
    except PackageNotFoundError:
        return None
