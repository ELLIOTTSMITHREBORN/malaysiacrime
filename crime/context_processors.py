from django.conf import settings


def map_tiles(request):
    """Tile server settings for the Leaflet maps, rendered with json_script in base.html."""
    return {'map_tiles': {'url': settings.OSM_TILE_URL, 'attribution': settings.OSM_TILE_ATTRIBUTION}}
