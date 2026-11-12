class PlannerException(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message

class ValidationException(PlannerException):
    pass

class ResourceNotFoundException(PlannerException):
    pass

class DuplicateResourceException(PlannerException):
    pass

class InvalidOperationException(PlannerException):
    pass

class StorageException(PlannerException):
    pass

