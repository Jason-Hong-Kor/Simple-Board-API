class DomainError(Exception):
    def __init__(self, detail: str) -> None:
        self.detail = detail
        super().__init__(detail)


class EmailAlreadyExists(DomainError):
    def __init__(self) -> None:
        super().__init__("이미 가입된 이메일입니다.")


class BoardNameAlreadyExists(DomainError):
    def __init__(self) -> None:
        super().__init__("이미 사용 중인 게시판 이름입니다.")


class InvalidCredentials(DomainError):
    def __init__(self) -> None:
        super().__init__("이메일 또는 비밀번호가 올바르지 않습니다.")


class Unauthenticated(DomainError):
    def __init__(self) -> None:
        super().__init__("인증이 필요합니다.")


class Forbidden(DomainError):
    def __init__(self) -> None:
        super().__init__("권한이 없습니다.")


class NotFound(DomainError):
    def __init__(self) -> None:
        super().__init__("대상을 찾을 수 없습니다.")


class EmptyUpdate(DomainError):
    def __init__(self) -> None:
        super().__init__("변경할 필드가 없습니다.")


class TooManyRequests(DomainError):
    def __init__(self) -> None:
        super().__init__("로그인 시도가 너무 많습니다. 잠시 후 다시 시도해 주세요.")


class DependencyUnavailable(DomainError):
    def __init__(self) -> None:
        super().__init__("요청을 처리할 수 없습니다.")
