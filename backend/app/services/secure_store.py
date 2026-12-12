from __future__ import annotations

import keyring


class CredentialStoreError(RuntimeError):
    pass


SERVICE_NAME = "ChatCAD-Doubao"
USERNAME = "default"


def _backend() -> object:
    backend = keyring.get_keyring()
    module = backend.__class__.__module__
    if not module.startswith("keyring.backends.Windows"):
        raise CredentialStoreError("Windows Credential Manager 不可用，已拒绝降级到明文存储")
    return backend


def get_api_key() -> str | None:
    _backend()
    try:
        return keyring.get_password(SERVICE_NAME, USERNAME)
    except Exception as exc:
        raise CredentialStoreError("读取 Windows Credential Manager 凭据失败") from exc


def set_api_key(api_key: str) -> None:
    if not api_key or not api_key.strip():
        raise CredentialStoreError("API Key 不能为空")
    _backend()
    try:
        keyring.set_password(SERVICE_NAME, USERNAME, api_key.strip())
    except Exception as exc:
        raise CredentialStoreError("保存到 Windows Credential Manager 失败") from exc


def delete_api_key() -> None:
    _backend()
    try:
        try:
            keyring.delete_password(SERVICE_NAME, USERNAME)
        except keyring.errors.PasswordDeleteError:
            pass
    except Exception as exc:
        raise CredentialStoreError("从 Windows Credential Manager 删除凭据失败") from exc
