from urllib.parse import urlparse

from app.schemas.ingestion import Candidate


class CandidateRejected(ValueError):
    def __init__(self, reason_code: str) -> None:
        self.reason_code = reason_code
        super().__init__(reason_code)


def validate_candidate(candidate: Candidate) -> None:
    if candidate.source != "github" or candidate.kind != "repository":
        raise CandidateRejected("unsupported_candidate_type")
    if candidate.metadata.is_private:
        raise CandidateRejected("private_repository")
    url = urlparse(str(candidate.canonical_url))
    metadata_url = urlparse(str(candidate.metadata.canonical_url))
    if (
        url.scheme != "https"
        or url.hostname != "github.com"
        or url.username
        or url.password
        or url.port
        or url.query
        or url.fragment
    ):
        raise CandidateRejected("invalid_canonical_url")
    parts = [part for part in url.path.split("/") if part]
    identity_parts = candidate.metadata.name_with_owner.split("/")
    if (
        len(parts) != 2
        or len(identity_parts) != 2
        or any(part in {".", ".."} for part in parts)
        or [part.casefold() for part in parts] != [part.casefold() for part in identity_parts]
        or candidate.metadata.name.casefold() != identity_parts[1].casefold()
    ):
        raise CandidateRejected("invalid_repository_path")
    if url.geturl().rstrip("/") != metadata_url.geturl().rstrip("/"):
        raise CandidateRejected("canonical_url_mismatch")
    if not candidate.external_id.strip() or len(candidate.external_id) > 255:
        raise CandidateRejected("invalid_external_id")
