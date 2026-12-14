
from abc import ABC, abstractmethod


class Notifier(ABC):

    @abstractmethod
    def send(self, message: str) -> None:
        pass


class EmailNotifier(Notifier):

    def send(self, message: str) -> None:
        print(f"Email: {message}")


class SlackNotifier(Notifier):

    def send(self, message: str) -> None:
        print(f"Slack: {message}")


class TeamsNotifier(Notifier):

    def send(self, message: str) -> None:
        print(f"Teams: {message}")


def notify(notifier: Notifier, message: str) -> None:
    notifier.send(message)
