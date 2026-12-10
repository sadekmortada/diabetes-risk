"""Print the model version the registry's champion alias points to (empty if none)."""

from ml.registry import configure_tracking, get_champion

client, name = configure_tracking()
champion = get_champion(client, name)
print(champion.version if champion else "")
