from dataclasses import dataclass


class JobCapacityExceededError(RuntimeError):

    pass


@dataclass(frozen=True)
class JobAdmissionPolicy:

    max_outstanding_jobs: int = 1000

    def __post_init__(self):

        if self.max_outstanding_jobs <= 0:

            raise ValueError(
                "Maximum outstanding jobs "
                "must be positive"
            )

    def validate(
        self,
        outstanding_jobs: int,
    ):

        if (
            outstanding_jobs
            >= self.max_outstanding_jobs
        ):

            raise JobCapacityExceededError(
                "Background job capacity exceeded"
            )