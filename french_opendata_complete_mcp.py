#!/usr/bin/env python3
"""
Serveur MCP complet pour data.gouv.fr + 4 APIs nationales françaises
- data.gouv.fr : Données publiques
- IGN Géoplateforme : Cartographie (WMTS, WMS, WFS, Navigation)
- API Adresse : Géocodage national
- API Geo : Découpage administratif
"""

import json
import os
from typing import Annotated, Optional

import httpx
from mcp.server.mcpserver import MCPServer
from pydantic import Field

from ign_geo_services import IGNGeoServices

# Configuration
API_BASE_URL = "https://www.data.gouv.fr/api/1"
API_ADRESSE_URL = "https://api-adresse.data.gouv.fr"
API_GEO_URL = "https://geo.api.gouv.fr"
API_KEY = os.getenv("DATAGOUV_API_KEY", "")

# Initialisation
app = MCPServer("french-opendata-complete-mcp")
ign_services = IGNGeoServices()


def _json(data) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


# ============================================================================
# TOOLS - DATA.GOUV.FR
# ============================================================================

@app.tool(description="Rechercher des jeux de données sur data.gouv.fr avec filtres avancés", structured_output=False)
async def search_datasets(
    q: Annotated[str, Field(description="Requête de recherche")],
    organization: Annotated[Optional[str], Field(description="Filtrer par organisation")] = None,
    tag: Annotated[Optional[str], Field(description="Filtrer par tag")] = None,
    page_size: Annotated[int, Field(description="Nombre de résultats (max 100)")] = 20,
) -> str:
    params = {"q": q, "page_size": page_size}
    if organization:
        params["organization"] = organization
    if tag:
        params["tag"] = tag

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(f"{API_BASE_URL}/datasets/", params=params)
        response.raise_for_status()
        data = response.json()

    results = []
    for ds in data.get("data", []):
        results.append({
            "title": ds.get("title"),
            "id": ds.get("id"),
            "slug": ds.get("slug"),
            "description": ds.get("description", "")[:200],
            "organization": ds.get("organization", {}).get("name"),
            "url": f"https://www.data.gouv.fr/fr/datasets/{ds.get('slug')}/",
        })

    return _json({"total": data.get("total"), "results": results})


@app.tool(description="Obtenir les détails complets d'un dataset par son ID ou slug", structured_output=False)
async def get_dataset(
    dataset_id: Annotated[str, Field(description="ID ou slug du dataset")],
) -> str:
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(f"{API_BASE_URL}/datasets/{dataset_id}/")
        response.raise_for_status()
        data = response.json()

    result = {
        "title": data.get("title"),
        "description": data.get("description"),
        "url": f"https://www.data.gouv.fr/fr/datasets/{data.get('slug')}/",
        "organization": data.get("organization", {}).get("name"),
        "tags": data.get("tags", []),
        "license": data.get("license"),
        "frequency": data.get("frequency"),
        "resources_count": len(data.get("resources", [])),
    }
    return _json(result)


@app.tool(description="Rechercher des organisations publiques sur data.gouv.fr", structured_output=False)
async def search_organizations(
    q: Annotated[str, Field(description="Nom de l'organisation")],
    page_size: Annotated[int, Field(description="Nombre de résultats")] = 20,
) -> str:
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(
            f"{API_BASE_URL}/organizations/", params={"q": q, "page_size": page_size}
        )
        response.raise_for_status()
        data = response.json()

    results = []
    for org in data.get("data", []):
        results.append({
            "name": org.get("name"),
            "id": org.get("id"),
            "slug": org.get("slug"),
            "url": f"https://www.data.gouv.fr/fr/organizations/{org.get('slug')}/",
        })
    return _json(results)


@app.tool(description="Obtenir les détails d'une organisation", structured_output=False)
async def get_organization(
    org_id: Annotated[str, Field(description="ID ou slug de l'organisation")],
) -> str:
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(f"{API_BASE_URL}/organizations/{org_id}/")
        response.raise_for_status()
        data = response.json()

    result = {
        "name": data.get("name"),
        "description": data.get("description"),
        "url": f"https://www.data.gouv.fr/fr/organizations/{data.get('slug')}/",
        "datasets_count": data.get("metrics", {}).get("datasets"),
    }
    return _json(result)


@app.tool(description="Rechercher des réutilisations (applications, visualisations) de données", structured_output=False)
async def search_reuses(
    q: Annotated[str, Field(description="Requête de recherche")],
    page_size: Annotated[int, Field(description="Nombre de résultats")] = 20,
) -> str:
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(
            f"{API_BASE_URL}/reuses/", params={"q": q, "page_size": page_size}
        )
        response.raise_for_status()
        data = response.json()

    results = []
    for reuse in data.get("data", []):
        results.append({
            "title": reuse.get("title"),
            "url": reuse.get("url"),
            "type": reuse.get("type"),
        })
    return _json(results)


@app.tool(description="Lister les ressources (fichiers) d'un dataset", structured_output=False)
async def get_dataset_resources(
    dataset_id: Annotated[str, Field(description="ID du dataset")],
) -> str:
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(f"{API_BASE_URL}/datasets/{dataset_id}/")
        response.raise_for_status()
        data = response.json()

    resources = []
    for res in data.get("resources", []):
        resources.append({
            "title": res.get("title"),
            "url": res.get("url"),
            "format": res.get("format"),
            "filesize": res.get("filesize"),
        })
    return _json(resources)


# ============================================================================
# TOOLS - IGN GÉOPLATEFORME
# ============================================================================

@app.tool(description="Lister toutes les couches cartographiques WMTS disponibles (tuiles pré-générées)", structured_output=False)
async def list_wmts_layers() -> str:
    async with httpx.AsyncClient(timeout=30.0) as client:
        layers = await ign_services.list_wmts_layers(client)
    return _json(layers)


@app.tool(description="Rechercher des couches WMTS par mots-clés (ex: 'orthophoto', 'cadastre', 'admin')", structured_output=False)
async def search_wmts_layers(
    query: Annotated[str, Field(description="Mots-clés de recherche")],
) -> str:
    async with httpx.AsyncClient(timeout=30.0) as client:
        layers = await ign_services.search_layers(client, "wmts", query)
    return _json(layers)


@app.tool(description="Générer l'URL d'une tuile WMTS pour intégration dans une application", structured_output=False)
def get_wmts_tile_url(
    layer: Annotated[str, Field(description="Nom de la couche")],
    z: Annotated[int, Field(description="Niveau de zoom (0-20)")],
    x: Annotated[int, Field(description="Coordonnée X de la tuile")],
    y: Annotated[int, Field(description="Coordonnée Y de la tuile")],
) -> str:
    url = ign_services.get_wmts_tile_url(layer, z, x, y)
    return json.dumps({"url": url}, indent=2)


@app.tool(description="Lister toutes les couches WMS disponibles (cartes à la demande)", structured_output=False)
async def list_wms_layers() -> str:
    async with httpx.AsyncClient(timeout=30.0) as client:
        layers = await ign_services.list_wms_layers(client)
    return _json(layers)


@app.tool(description="Rechercher des couches WMS par mots-clés", structured_output=False)
async def search_wms_layers(
    query: Annotated[str, Field(description="Mots-clés de recherche")],
) -> str:
    async with httpx.AsyncClient(timeout=30.0) as client:
        layers = await ign_services.search_layers(client, "wms", query)
    return _json(layers)


@app.tool(description="Générer l'URL d'une carte WMS personnalisée (bbox, taille, format)", structured_output=False)
def get_wms_map_url(
    layers: Annotated[str, Field(description="Couches séparées par des virgules")],
    bbox: Annotated[str, Field(description="Bbox format: minx,miny,maxx,maxy (EPSG:4326)")],
    width: Annotated[int, Field(description="Largeur en pixels")] = 800,
    height: Annotated[int, Field(description="Hauteur en pixels")] = 600,
    format: Annotated[str, Field(description="Format d'image")] = "image/png",
) -> str:
    url = ign_services.get_wms_map_url(layers, bbox, width, height, format)
    return json.dumps({"url": url}, indent=2)


@app.tool(description="Lister tous les types de features WFS (données vectorielles)", structured_output=False)
async def list_wfs_features() -> str:
    async with httpx.AsyncClient(timeout=30.0) as client:
        features = await ign_services.list_wfs_features(client)
    return _json(features)


@app.tool(description="Rechercher des features WFS par mots-clés", structured_output=False)
async def search_wfs_features(
    query: Annotated[str, Field(description="Mots-clés de recherche")],
) -> str:
    async with httpx.AsyncClient(timeout=30.0) as client:
        features = await ign_services.search_layers(client, "wfs", query)
    return _json(features)


@app.tool(description="Récupérer des données vectorielles WFS (GeoJSON)", structured_output=False)
async def get_wfs_features(
    typename: Annotated[str, Field(description="Type de feature")],
    bbox: Annotated[Optional[str], Field(description="Bbox optionnel")] = None,
    max_features: Annotated[int, Field(description="Nombre max de features")] = 100,
) -> str:
    params = {
        "service": "WFS",
        "version": "2.0.0",
        "request": "GetFeature",
        "typename": typename,
        "outputFormat": "application/json",
        "count": max_features,
    }
    if bbox:
        params["bbox"] = bbox

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(ign_services.WFS_URL, params=params)
        response.raise_for_status()
        data = response.json()

    return _json(data)


@app.tool(description="Calculer un itinéraire entre deux points avec l'API IGN Navigation (voiture, piéton, etc.)", structured_output=False)
async def calculate_route(
    start_lon: Annotated[float, Field(description="Longitude du point de départ")],
    start_lat: Annotated[float, Field(description="Latitude du point de départ")],
    end_lon: Annotated[float, Field(description="Longitude du point d'arrivée")],
    end_lat: Annotated[float, Field(description="Latitude du point d'arrivée")],
    resource: Annotated[str, Field(description="Moteur de calcul (bdtopo-valhalla, bdtopo-osrm, bdtopo-pgr)")] = "bdtopo-valhalla",
    profile: Annotated[str, Field(description="Profil de déplacement (car, pedestrian)")] = "car",
    optimization: Annotated[str, Field(description="Type d'optimisation (fastest, shortest)")] = "fastest",
    get_steps: Annotated[bool, Field(description="Retourner les instructions détaillées")] = True,
    intermediates: Annotated[Optional[str], Field(description="Points intermédiaires (format: lon1,lat1|lon2,lat2)")] = None,
    constraints: Annotated[Optional[str], Field(description="Contraintes de voyage (ex: avoidTolls, avoidHighways)")] = None,
) -> str:
    async with httpx.AsyncClient(timeout=30.0) as client:
        result = await ign_services.calculate_route(
            client,
            start_lon=start_lon,
            start_lat=start_lat,
            end_lon=end_lon,
            end_lat=end_lat,
            resource=resource,
            profile=profile,
            optimization=optimization,
            get_steps=get_steps,
            intermediates=intermediates,
            constraints=constraints,
        )
    return _json(result)


@app.tool(description="Calculer une zone accessible depuis un point en un temps donné (isochrone) ou une distance donnée (isodistance)", structured_output=False)
async def calculate_isochrone(
    lon: Annotated[float, Field(description="Longitude du point de référence")],
    lat: Annotated[float, Field(description="Latitude du point de référence")],
    cost_value: Annotated[int, Field(description="Valeur de coût : temps en secondes pour isochrone (ex: 600 = 10min) ou distance en mètres pour isodistance")],
    resource: Annotated[str, Field(description="Moteur de calcul (bdtopo-valhalla, bdtopo-osrm, bdtopo-pgr)")] = "bdtopo-valhalla",
    profile: Annotated[str, Field(description="Profil de déplacement (car, pedestrian)")] = "car",
    cost_type: Annotated[str, Field(description="Type de coût (time pour isochrone, distance pour isodistance)")] = "time",
    direction: Annotated[str, Field(description="Direction (departure: zone accessible depuis le point, arrival: zone depuis laquelle on peut rejoindre le point)")] = "departure",
    constraints: Annotated[Optional[str], Field(description="Contraintes de voyage (ex: avoidTolls, avoidHighways)")] = None,
) -> str:
    async with httpx.AsyncClient(timeout=30.0) as client:
        result = await ign_services.calculate_isochrone(
            client,
            lon=lon,
            lat=lat,
            cost_value=cost_value,
            resource=resource,
            profile=profile,
            cost_type=cost_type,
            direction=direction,
            constraints=constraints,
        )
    return _json(result)


# ============================================================================
# TOOLS - API ADRESSE
# ============================================================================

@app.tool(description="Convertir une adresse en coordonnées GPS (géocodage)", structured_output=False)
async def geocode_address(
    address: Annotated[str, Field(description="Adresse à géocoder")],
    limit: Annotated[int, Field(description="Nombre de résultats")] = 5,
) -> str:
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(
            f"{API_ADRESSE_URL}/search/", params={"q": address, "limit": limit}
        )
        response.raise_for_status()
        data = response.json()

    results = []
    for feature in data.get("features", []):
        props = feature.get("properties", {})
        coords = feature.get("geometry", {}).get("coordinates", [])
        results.append({
            "label": props.get("label"),
            "score": props.get("score"),
            "longitude": coords[0] if len(coords) > 0 else None,
            "latitude": coords[1] if len(coords) > 1 else None,
            "type": props.get("type"),
            "city": props.get("city"),
            "postcode": props.get("postcode"),
        })
    return _json(results)


@app.tool(description="Convertir des coordonnées GPS en adresse (géocodage inverse)", structured_output=False)
async def reverse_geocode(
    lat: Annotated[float, Field(description="Latitude")],
    lon: Annotated[float, Field(description="Longitude")],
) -> str:
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(f"{API_ADRESSE_URL}/reverse/", params={"lat": lat, "lon": lon})
        response.raise_for_status()
        data = response.json()

    results = []
    for feature in data.get("features", []):
        props = feature.get("properties", {})
        results.append({
            "label": props.get("label"),
            "score": props.get("score"),
            "type": props.get("type"),
            "city": props.get("city"),
            "postcode": props.get("postcode"),
        })
    return _json(results)


@app.tool(description="Autocomplétion d'adresses pour formulaires", structured_output=False)
async def search_addresses(
    q: Annotated[str, Field(description="Début d'adresse")],
    limit: Annotated[int, Field(description="Nombre de résultats")] = 5,
) -> str:
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(
            f"{API_ADRESSE_URL}/search/", params={"q": q, "limit": limit, "autocomplete": 1}
        )
        response.raise_for_status()
        data = response.json()

    results = []
    for feature in data.get("features", []):
        props = feature.get("properties", {})
        results.append({
            "label": props.get("label"),
            "type": props.get("type"),
            "city": props.get("city"),
        })
    return _json(results)


# ============================================================================
# TOOLS - API GEO
# ============================================================================

@app.tool(description="Rechercher des communes par nom ou code postal", structured_output=False)
async def search_communes(
    nom: Annotated[Optional[str], Field(description="Nom de la commune")] = None,
    code_postal: Annotated[Optional[str], Field(description="Code postal")] = None,
    fields: Annotated[str, Field(description="Champs à retourner")] = "nom,code,codesPostaux,population",
) -> str:
    params = {"fields": fields}
    if nom:
        params["nom"] = nom
    if code_postal:
        params["codePostal"] = code_postal

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(f"{API_GEO_URL}/communes", params=params)
        response.raise_for_status()
        data = response.json()

    return _json(data)


@app.tool(description="Obtenir toutes les informations d'une commune (population, département, région)", structured_output=False)
async def get_commune_info(
    code: Annotated[str, Field(description="Code INSEE de la commune")],
) -> str:
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(
            f"{API_GEO_URL}/communes/{code}",
            params={"fields": "nom,code,codesPostaux,population,departement,region"},
        )
        response.raise_for_status()
        data = response.json()

    return _json(data)


@app.tool(description="Lister toutes les communes d'un département", structured_output=False)
async def get_departement_communes(
    code: Annotated[str, Field(description="Code du département (ex: 75, 2A)")],
) -> str:
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(f"{API_GEO_URL}/departements/{code}/communes")
        response.raise_for_status()
        data = response.json()

    return _json(data)


@app.tool(description="Rechercher des départements", structured_output=False)
async def search_departements(
    nom: Annotated[Optional[str], Field(description="Nom du département")] = None,
) -> str:
    params = {}
    if nom:
        params["nom"] = nom

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(f"{API_GEO_URL}/departements", params=params)
        response.raise_for_status()
        data = response.json()

    return _json(data)


@app.tool(description="Rechercher des régions", structured_output=False)
async def search_regions(
    nom: Annotated[Optional[str], Field(description="Nom de la région")] = None,
) -> str:
    params = {}
    if nom:
        params["nom"] = nom

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(f"{API_GEO_URL}/regions", params=params)
        response.raise_for_status()
        data = response.json()

    return _json(data)


@app.tool(description="Obtenir les informations détaillées d'une région", structured_output=False)
async def get_region_info(
    code: Annotated[str, Field(description="Code de la région")],
) -> str:
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(f"{API_GEO_URL}/regions/{code}")
        response.raise_for_status()
        data = response.json()

    return _json(data)


def main():
    """Point d'entrée principal"""
    app.run(transport="stdio")


if __name__ == "__main__":
    main()
