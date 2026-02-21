from fastapi import HTTPException, status


class NotFoundError(HTTPException):
    def __init__(self, resource: str = "리소스"):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{resource}을(를) 찾을 수 없습니다",
        )


class ConflictError(HTTPException):
    def __init__(self, detail: str = "이미 존재하는 리소스입니다"):
        super().__init__(status_code=status.HTTP_409_CONFLICT, detail=detail)


class BadRequestError(HTTPException):
    def __init__(self, detail: str = "잘못된 요청입니다"):
        super().__init__(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)


class ForbiddenError(HTTPException):
    def __init__(self, detail: str = "권한이 없습니다"):
        super().__init__(status_code=status.HTTP_403_FORBIDDEN, detail=detail)
