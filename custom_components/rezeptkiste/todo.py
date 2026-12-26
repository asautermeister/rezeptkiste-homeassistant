"""Neueste Einkaufsliste als To-do-Liste (nur lesen)."""

from typing import Any

from homeassistant.components.todo import TodoItem, TodoItemStatus, TodoListEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import RezeptkisteConfigEntry, ShoppingCoordinator
from .entity import RezeptkisteEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RezeptkisteConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Liste anlegen, wenn die Einkaufsliste verfügbar ist."""
    if shopping := entry.runtime_data.shopping:
        async_add_entities([ShoppingList(shopping, "shopping_list")])


class ShoppingList(RezeptkisteEntity[ShoppingCoordinator], TodoListEntity):
    """Einträge der neuesten Liste. Abhaken geht nur in der Rezeptkiste."""

    @property
    def todo_items(self) -> list[TodoItem]:
        """Alle Einträge, ohne Liste keine."""
        if not (data := self.coordinator.data):
            return []
        return [
            TodoItem(
                uid=str(e["id"]),
                summary=e["text"],
                status=TodoItemStatus.COMPLETED if e["done"] else TodoItemStatus.NEEDS_ACTION,
                description=e["note"],
            )
            for e in data["entries"]
        ]

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Titel und Link der Liste."""
        if not (data := self.coordinator.data):
            return None
        return {"title": data["title"], "url": data["url"]}
