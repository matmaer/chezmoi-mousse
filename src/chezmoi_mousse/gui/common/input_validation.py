import re
from urllib.parse import urlparse

from textual.validation import URL, Failure, ValidationResult, Validator

from chezmoi_mousse.core.str_enums import UrlLibScheme

__all__ = [
    "GuessHttps",
    "GuessSsh",
    "HttpsUrl",
    "SshScp",
    "SshUrl",
    "is_safe_ascii_token",
]


_SAFE_PATH_RE = re.compile(r"^/[a-zA-Z0-9._~/-]+\Z")
_SAFE_USER_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]*\Z")
_SHORTHAND_SEGMENT_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]*\Z")
_HOST_RE = re.compile(
    r"^(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]*[a-zA-Z0-9])?\.)+[a-zA-Z0-9](?:[a-zA-Z0-9-]*[a-zA-Z0-9])?\Z"
)
_IPV4_OCTET = r"(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)"


def is_safe_ascii_token(value: str, *, max_len: int = 512) -> bool:
    """Reject empty, oversized, non-ASCII, leading-dash, whitespace, or control-char
    strings."""
    if not value or len(value) > max_len:
        return False
    if not value.isascii() or value.startswith("-"):
        return False
    # Reject C0 control chars (0x00-0x1F), space (0x20), and DEL (0x7F)
    return all(33 <= ord(ch) <= 126 for ch in value)


def _is_reasonable_shorthand(value: str) -> bool:
    # Check if reasonable shorthand, like user, user/repo, or host/user[/repo...]
    if "://" in value or "@" in value or ":" in value:
        return False
    if value.startswith("/") or value.endswith("/") or "//" in value:
        return False

    parts = value.split("/")
    first = parts[0]

    # chezmoi guess 'user' or 'user/repo', defaults to github.com
    if "." not in first:
        if len(parts) not in (1, 2):
            return False
        return all(_SHORTHAND_SEGMENT_RE.fullmatch(part) is not None for part in parts)

    # chezmoi guess 'host/user' or 'host/user/repo[...]', requires dotted hostname and
    # at least user segment
    if len(parts) < 2 or not _HOST_RE.fullmatch(first):
        return False
    return all(_SHORTHAND_SEGMENT_RE.fullmatch(part) is not None for part in parts[1:])


class _StrictSchemeUrl(URL):
    # base for scheme-locked URLs using urlparse and Textual's URL class

    SCHEME: str | None = None

    class InvalidStrictUrl(Failure): ...

    def validate(self, value: str) -> ValidationResult:
        if not is_safe_ascii_token(value) or not value.startswith(f"{self.SCHEME}://"):
            return ValidationResult.failure([self.InvalidStrictUrl(self, value)])

        base_result = super().validate(value)
        if not base_result.is_valid:
            return base_result
        parsed = urlparse(value)
        if parsed.scheme.lower() != self.SCHEME:
            return ValidationResult.failure([self.InvalidStrictUrl(self, value)])
        if parsed.query or parsed.fragment or not parsed.hostname:
            return ValidationResult.failure([self.InvalidStrictUrl(self, value)])
        if parsed.password is not None:
            return ValidationResult.failure([self.InvalidStrictUrl(self, value)])
        if parsed.username and not _SAFE_USER_RE.fullmatch(parsed.username):
            return ValidationResult.failure([self.InvalidStrictUrl(self, value)])
        if not _SAFE_PATH_RE.fullmatch(parsed.path):
            return ValidationResult.failure([self.InvalidStrictUrl(self, value)])

        return self.success()


class HttpsUrl(_StrictSchemeUrl):
    # for explicit `https://` repository URLs

    SCHEME = UrlLibScheme.https_url.value

    def describe_failure(self, failure: Failure) -> str | None:
        if isinstance(failure, _StrictSchemeUrl.InvalidStrictUrl):
            return "Must be a valid https:// URL without embedded credentials."
        return super().describe_failure(failure)


class SshUrl(_StrictSchemeUrl):
    # for explicit ssh:// repository URLs

    SCHEME = UrlLibScheme.ssh_url.value

    def describe_failure(self, failure: Failure) -> str | None:
        if isinstance(failure, _StrictSchemeUrl.InvalidStrictUrl):
            return (
                "Must be a valid ssh:// URL (e.g. ssh://git@github.com/user/repo.git)."
            )
        return super().describe_failure(failure)


class SshScp(Validator):
    # For SSH SCP-style addresses, like user@host:path

    SCP_PATTERN = re.compile(
        r"^(?P<user>[a-zA-Z0-9][a-zA-Z0-9._-]*)"
        r"@"
        r"(?P<host>"
        r"(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]*[a-zA-Z0-9])?\.)*[a-zA-Z0-9](?:[a-zA-Z0-9-]*[a-zA-Z0-9])?"
        rf"|(?:{_IPV4_OCTET}\.){{3}}{_IPV4_OCTET}"
        r"|\[[0-9a-fA-F:]+\]"
        r")"
        r":"
        r"(?P<path>[a-zA-Z0-9._~][a-zA-Z0-9._/~-]*)\Z"
    )

    class InvalidSshScp(Failure): ...

    def validate(self, value: str) -> ValidationResult:
        if not is_safe_ascii_token(value) or not self.SCP_PATTERN.fullmatch(value):
            return ValidationResult.failure([SshScp.InvalidSshScp(self, value)])
        return self.success()

    def describe_failure(self, failure: Failure) -> str | None:
        if isinstance(failure, SshScp.InvalidSshScp):
            return (
                "Must be a valid SCP-style address, like git@github.com:user/repo.git"
            )


class GuessHttps(Validator):
    # chezmoi init <repo>, without `--ssh`, guess is true

    class InvalidGuessHttps(Failure): ...

    def __init__(self) -> None:
        super().__init__()
        self._https_validator = HttpsUrl()

    def validate(self, value: str) -> ValidationResult:
        if not is_safe_ascii_token(value):
            return ValidationResult.failure([GuessHttps.InvalidGuessHttps(self, value)])
        if (
            _is_reasonable_shorthand(value)
            or self._https_validator.validate(value).is_valid
        ):
            return self.success()
        return ValidationResult.failure([GuessHttps.InvalidGuessHttps(self, value)])

    def describe_failure(self, failure: Failure) -> str | None:
        if isinstance(failure, GuessHttps.InvalidGuessHttps):
            return (
                "Should be a shorthand like user, user/repo, host/user/repo or "
                "https:// URL."
            )


class GuessSsh(Validator):
    # for chezmoi init --ssh <repo>, guess is true

    class InvalidGuessSsh(Failure): ...

    def __init__(self) -> None:
        super().__init__()
        self._scp_validator = SshScp()
        self._ssh_url_validator = SshUrl()

    def validate(self, value: str) -> ValidationResult:
        if not is_safe_ascii_token(value):
            return ValidationResult.failure([GuessSsh.InvalidGuessSsh(self, value)])
        if (
            _is_reasonable_shorthand(value)
            or self._scp_validator.validate(value).is_valid
            or self._ssh_url_validator.validate(value).is_valid
        ):
            return self.success()
        return ValidationResult.failure([GuessSsh.InvalidGuessSsh(self, value)])

    def describe_failure(self, failure: Failure) -> str | None:
        if isinstance(failure, GuessSsh.InvalidGuessSsh):
            return (
                "Should be a shorthand like (user, user/repo, host/user/repo) or "
                "SSH address."
            )
