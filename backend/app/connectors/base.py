from typing import Protocol


class DataConnector(Protocol):
    def get_capabilities(self) -> list[dict]: ...

    def execute(self, tool_name: str, parameters: dict) -> dict: ...
