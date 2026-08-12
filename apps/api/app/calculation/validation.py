def validar_mes(mes: int) -> None:
    if mes < 1 or mes > 12:
        raise ValueError("Mes deve estar entre 1 e 12.")
