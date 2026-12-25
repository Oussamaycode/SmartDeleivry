from app.models import Zone
from app.modules.zones.schemas import ZoneRead


def zone_to_read(zone: Zone) -> ZoneRead:
    return ZoneRead(id=zone.id, name=zone.name, postal_code=zone.postal_code)
