import getpass
import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Credentials:
    project_id: str
    username: str = ""
    password: str = field(default="", repr=False)

    def __repr__(self) -> str:
        return f"Credentials(project_id={self.project_id!r}, username={self.username!r}, password='***')"

    def secrets(self) -> list[str]:
        return [s for s in (self.password,) if s]

    def redact(self, text: str) -> str:
        for secret in self.secrets():
            text = text.replace(secret, "***")
        return text


def load_credentials(
    project_id: str | None = None, interactive: bool = False
) -> Credentials:
    project_id = project_id or os.environ.get("LAB_PROJECT_ID", "")
    username = os.environ.get("LAB_USERNAME", "")
    password = os.environ.get("LAB_PASSWORD", "")
    if interactive:
        project_id = project_id or input("Project ID do lab: ").strip()
        username = username or input("Usuário do lab: ").strip()
        password = password or getpass.getpass("Senha do lab: ")
    if not project_id:
        raise ValueError("LAB_PROJECT_ID não informado (env, --project-id ou prompt).")
    return Credentials(project_id=project_id, username=username, password=password)
