class CenarioBloqueadoError(RuntimeError):
    """Raised when a frozen or blocked scenario is edited."""


def validar_cenario_editavel(status: str, bloqueado: bool) -> None:
    if bloqueado or status == "congelado":
        raise CenarioBloqueadoError("Cenario congelado ou bloqueado nao pode ser alterado.")


def duplicar_nome_cenario(nome: str) -> str:
    return f"{nome} - copia"
