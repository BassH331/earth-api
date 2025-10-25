from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import requests
from typing import Optional, List
from pydantic import BaseModel
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

app = FastAPI(
    title="Soil Properties API",
    description="""
    API for fetching soil properties from ISDA Africa.
    
    Available endpoints:
    - `/`: Welcome message and API info
    - `/soil/all`: Get all soil properties for a location
    - `/soil/{property_name}`: Get a specific soil property for a location
    
    For detailed documentation, visit `/docs` or `/redoc`
    """,
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
async def root():
    """
    Welcome endpoint with API information and usage instructions
    """
    return {
        "message": "Welcome to the Soil Properties API",
        "description": "This API provides soil property data from ISDA Africa",
        "endpoints": {
            "all_properties": "/soil/all?lat={latitude}&lon={longitude}&depth={depth}",
            "single_property": "/soil/{property_name}?lat={latitude}&lon={longitude}&depth={depth}"
        },
        "available_properties": PROPERTIES,
        "documentation": {
            "swagger": "/docs",
            "redoc": "/redoc"
        }
    }

# Constants
BASE_URL = "https://api.isda-africa.com"
PROPERTIES = [
    "ph",
    "aluminium_extractable",
    "nitrogen_total",
    "phosphorous_extractable",
    "potassium_extractable",
    "magnesium_extractable"
]

class PropertyResponse(BaseModel):
    property_name: str
    value: float
    uncertainty_lower: float
    uncertainty_upper: float

class SoilProperties(BaseModel):
    properties: List[PropertyResponse]

def get_access_token():
    """Get access token from ISDA Africa API"""
    username = os.getenv("ISDA_USERNAME")
    password = os.getenv("ISDA_PASSWORD")
    
    payload = {"username": username, "password": password}
    response = requests.post(f"{BASE_URL}/login", data=payload)
    
    if response.status_code != 200:
        raise HTTPException(status_code=401, detail="Failed to authenticate with ISDA API")
    
    return response.json().get("access_token")

def get_soil_property(lat: float, lon: float, property_name: str, depth: str, access_token: str) -> PropertyResponse:
    """Get a specific soil property from ISDA Africa API"""
    headers = {"Authorization": f"Bearer {access_token}"}
    response = requests.get(
        f"{BASE_URL}/isdasoil/v2/soilproperty?lat={lat}&lon={lon}&property={property_name}&depth={depth}",
        headers=headers
    )

    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail=f"Failed to fetch {property_name}")
    
    data = response.json()
    property_data = data['property'][property_name][0]
    
    return PropertyResponse(
        property_name=property_name,
        value=property_data['value']['value'],
        uncertainty_lower=property_data['uncertainty'][1]['lower_bound'],
        uncertainty_upper=property_data['uncertainty'][1]['upper_bound']
    )

@app.get("/soil/all", response_model=SoilProperties)
async def get_all_properties(lat: float, lon: float, depth: str = "0-20"):
    """
    Get all soil properties for a given location
    """
    access_token = get_access_token()
    properties = []
    
    for property_name in PROPERTIES:
        property_data = get_soil_property(lat, lon, property_name, depth, access_token)
        properties.append(property_data)
    
    return SoilProperties(properties=properties)

@app.get("/soil/{property_name}", response_model=PropertyResponse)
async def get_property(
    property_name: str,
    lat: float,
    lon: float,
    depth: str = "0-20"
):
    """
    Get a specific soil property for a given location
    """
    if property_name not in PROPERTIES:
        raise HTTPException(status_code=400, detail=f"Invalid property. Must be one of: {', '.join(PROPERTIES)}")
    
    access_token = get_access_token()
    return get_soil_property(lat, lon, property_name, depth, access_token)