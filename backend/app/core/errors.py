"""Errors raised by services and clients. The api/ layer turns them into HTTP responses."""


class RepoLensError(Exception):
    """Base class for all expected errors."""


class InvalidRepoUrlError(RepoLensError):
    """The URL is not https://github.com/<owner>/<repo>."""


class RepoNotFoundError(RepoLensError):
    """GitHub has no public repo with that owner and name."""


class RepoTooLargeError(RepoLensError):
    """The repo is over a download, unpacked-size or file-count limit."""


class GitHubError(RepoLensError):
    """GitHub returned an error or could not be reached."""


class RepoNotIndexedError(RepoLensError):
    """The repo has not been ingested (or its index was lost on restart)."""


class ConfigError(RepoLensError):
    """The server is missing a required setting (e.g. GEMINI_API_KEY)."""


class EmbeddingError(RepoLensError):
    """The embedding service failed, could not be reached, or returned the wrong number of vectors."""


class LLMError(RepoLensError):
    """The LLM failed on both the main and backup model, or returned no text."""


class InvalidQuestionError(RepoLensError):
    """The question is empty or too long."""
