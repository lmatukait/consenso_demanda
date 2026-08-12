from uuid import UUID

_PANEL_CACHE: dict[tuple[object, ...], dict[str, object]] = {}


def get_panel_cache(key: tuple[object, ...]) -> dict[str, object] | None:
    return _PANEL_CACHE.get(key)


def set_panel_cache(key: tuple[object, ...], value: dict[str, object]) -> None:
    _PANEL_CACHE[key] = value


def invalidate_panel_cache(cenario_id: UUID | str) -> None:
    scenario_key = str(cenario_id)
    for key in list(_PANEL_CACHE):
        if len(key) > 1 and key[1] == scenario_key:
            _PANEL_CACHE.pop(key, None)


def invalidate_panel_cache_for_year(year: int) -> None:
    for key in list(_PANEL_CACHE):
        if len(key) > 4 and key[0] == "painel_matriz" and key[4] == int(year):
            _PANEL_CACHE.pop(key, None)
