# Build-time version fallback for the bundled WebUI (no .git in the fnOS package).
# api.updates._detect_webui_version() reads this when git is unavailable and
# freezes the ?v=<version> static-asset cache-busting stamp. The templates
# prepend "v=" themselves, so the value carries no prefix.
__version__ = "0.52.568"
