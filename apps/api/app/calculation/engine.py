from uuid import UUID


def calcular_cenario(cenario_id: UUID) -> dict[str, str]:
    return {"cenario_id": str(cenario_id), "status": "not_calculated"}


def comparar_cenarios(cenario_a: UUID, cenario_b: UUID) -> dict[str, str]:
    return {
        "cenario_a": str(cenario_a),
        "cenario_b": str(cenario_b),
        "status": "comparison_not_calculated",
    }
