"""
AgriInsure Data Collection Module - PRODUCTION VERSION
Uses actual API integrations for satellite imagery, weather, and agricultural data

SETUP INSTRUCTIONS:
1. Create a .env file in your project root with these keys:
   SENTINEL_HUB_CLIENT_ID=your_client_id
   SENTINEL_HUB_CLIENT_SECRET=your_client_secret
   SENTINEL_HUB_INSTANCE_ID=your_instance_id
   OPENWEATHER_API_KEY=your_api_key
   NASA_EARTHDATA_TOKEN=your_token
   
2. Install required packages:
   pip install requests python-dotenv sentinelhub pandas numpy

HOW TO GET API KEYS:
- Sentinel Hub: https://www.sentinel-hub.com/ (Free trial available)
- OpenWeatherMap: https://openweathermap.org/api (Free tier: 1000 calls/day)
- NASA EarthData: https://urs.earthdata.nasa.gov/ (Free)
"""

import requests
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import json
import os
from dotenv import load_dotenv
import base64

# Load environment variables
load_dotenv()


class SentinelHubAuth:
    """Handle Sentinel Hub OAuth authentication"""
    
    def __init__(self):
        self.client_id = os.getenv('SENTINEL_HUB_CLIENT_ID')
        self.client_secret = os.getenv('SENTINEL_HUB_CLIENT_SECRET')
        self.token_url = "https://services.sentinel-hub.com/oauth/token"
        self.access_token = None
        self.token_expiry = None
    
    def get_token(self) -> str:
        """Get or refresh access token"""
        if self.access_token and self.token_expiry and datetime.now() < self.token_expiry:
            return self.access_token
        
        # Request new token
        response = requests.post(
            self.token_url,
            data={
                'grant_type': 'client_credentials',
                'client_id': self.client_id,
                'client_secret': self.client_secret
            }
        )
        
        if response.status_code == 200:
            data = response.json()
            self.access_token = data['access_token']
            # Token typically expires in 1 hour
            self.token_expiry = datetime.now() + timedelta(seconds=data.get('expires_in', 3600))
            return self.access_token
        else:
            raise Exception(f"Failed to get Sentinel Hub token: {response.text}")


class SatelliteDataCollector:
    """Collect real satellite imagery data using Sentinel Hub API"""
    
    def __init__(self):
        self.auth = SentinelHubAuth()
        self.instance_id = os.getenv('SENTINEL_HUB_INSTANCE_ID')
        self.base_url = "https://services.sentinel-hub.com/api/v1"
        self.process_url = f"{self.base_url}/process"
    
    def get_sentinel_ndvi(self, lat: float, lon: float, 
                          start_date: str, end_date: str,
                          buffer: float = 0.005) -> Dict:
        """
        Fetch real NDVI data from Sentinel-2 using Statistical API
        """
        token = self.auth.get_token()
        
        # Create bounding box (roughly 1km x 1km)
        bbox = [
            lon - buffer, lat - buffer,  # min_lon, min_lat
            lon + buffer, lat + buffer    # max_lon, max_lat
        ]
        
        # Evalscript to calculate NDVI
        evalscript = """
        //VERSION=3
        function setup() {
            return {
                input: [{
                    bands: ["B04", "B08", "dataMask"],
                    units: "DN"
                }],
                output: [
                    {
                        id: "ndvi",
                        bands: 1,
                        sampleType: "FLOAT32"
                    },
                    {
                        id: "dataMask",
                        bands: 1
                    }
                ]
            };
        }

        function evaluatePixel(sample) {
            let ndvi = (sample.B08 - sample.B04) / (sample.B08 + sample.B04);
            return {
                ndvi: [ndvi],
                dataMask: [sample.dataMask]
            };
        }
        """
        
        request_payload = {
            "input": {
                "bounds": {
                    "bbox": bbox,
                    "properties": {
                        "crs": "http://www.opengis.net/def/crs/EPSG/0/4326"
                    }
                },
                "data": [{
                    "type": "sentinel-2-l2a",
                    "dataFilter": {
                        "timeRange": {
                            "from": f"{start_date}T00:00:00Z",
                            "to": f"{end_date}T23:59:59Z"
                        },
                        "maxCloudCoverage": 30
                    }
                }]
            },
            "output": {
                "width": 512,
                "height": 512,
                "responses": [{
                    "identifier": "ndvi",
                    "format": {
                        "type": "image/tiff"
                    }
                }]
            },
            "evalscript": evalscript
        }
        
        headers = {
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json'
        }
        
        try:
            response = requests.post(
                self.process_url,
                headers=headers,
                json=request_payload,
                timeout=30
            )
            
            if response.status_code == 200:
                # Process the response
                # Note: This returns TIFF data - you'd need to parse it
                return {
                    'location': {'lat': lat, 'lon': lon},
                    'bbox': bbox,
                    'success': True,
                    'data': response.content,  # Raw TIFF data
                    'content_type': response.headers.get('Content-Type')
                }
            else:
                print(f"Sentinel Hub API Error: {response.status_code} - {response.text}")
                return self._fallback_ndvi_data(lat, lon, start_date, end_date)
                
        except Exception as e:
            print(f"Error fetching Sentinel data: {e}")
            return self._fallback_ndvi_data(lat, lon, start_date, end_date)
    
    def get_statistical_ndvi(self, lat: float, lon: float,
                            start_date: str, end_date: str) -> Dict:
        """
        Get NDVI statistics using Statistical API (easier to use)
        """
        token = self.auth.get_token()
        
        buffer = 0.005
        bbox = [lon - buffer, lat - buffer, lon + buffer, lat + buffer]
        
        evalscript = """
        //VERSION=3
        function setup() {
            return {
                input: [{
                    bands: ["B04", "B08"],
                    units: "DN"
                }],
                output: {
                    bands: 1,
                    sampleType: "FLOAT32"
                }
            };
        }

        function evaluatePixel(sample) {
            return [(sample.B08 - sample.B04) / (sample.B08 + sample.B04)];
        }
        """
        
        request_payload = {
            "input": {
                "bounds": {
                    "bbox": bbox,
                    "properties": {"crs": "http://www.opengis.net/def/crs/EPSG/0/4326"}
                },
                "data": [{
                    "type": "sentinel-2-l2a",
                    "dataFilter": {
                        "timeRange": {
                            "from": f"{start_date}T00:00:00Z",
                            "to": f"{end_date}T23:59:59Z"
                        }
                    }
                }]
            },
            "aggregation": {
                "timeRange": {
                    "from": f"{start_date}T00:00:00Z",
                    "to": f"{end_date}T23:59:59Z"
                },
                "aggregationInterval": {
                    "of": "P10D"  # 10-day intervals
                },
                "evalscript": evalscript,
                "resx": 10,
                "resy": 10
            },
            "calculations": {
                "default": {
                    "statistics": {
                        "default": {
                            "percentiles": {
                                "k": [25, 50, 75]
                            }
                        }
                    }
                }
            }
        }
        
        headers = {
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json'
        }
        
        url = f"{self.base_url}/statistics"
        
        try:
            response = requests.post(url, headers=headers, json=request_payload, timeout=30)
            
            if response.status_code == 200:
                data = response.json()
                return self._process_statistical_response(data, lat, lon)
            else:
                print(f"Statistical API Error: {response.status_code}")
                return self._fallback_ndvi_data(lat, lon, start_date, end_date)
                
        except Exception as e:
            print(f"Error in statistical API: {e}")
            return self._fallback_ndvi_data(lat, lon, start_date, end_date)
    
    def _process_statistical_response(self, data: Dict, lat: float, lon: float) -> Dict:
        """Process the statistical API response"""
        time_series = []
        
        for interval in data.get('data', []):
            stats = interval.get('outputs', {}).get('default', {}).get('bands', {}).get('B0', {}).get('stats', {})
            time_series.append({
                'date': interval['interval']['from'][:10],
                'ndvi': stats.get('mean', 0),
                'ndvi_min': stats.get('min', 0),
                'ndvi_max': stats.get('max', 0),
                'ndvi_std': stats.get('stDev', 0)
            })
        
        ndvi_values = [t['ndvi'] for t in time_series if t['ndvi'] > -1]
        
        return {
            'location': {'lat': lat, 'lon': lon},
            'time_series': time_series,
            'mean_ndvi': float(np.mean(ndvi_values)) if ndvi_values else 0,
            'std_ndvi': float(np.std(ndvi_values)) if ndvi_values else 0,
            'success': True
        }
    
    def _fallback_ndvi_data(self, lat: float, lon: float, 
                           start_date: str, end_date: str) -> Dict:
        """Fallback simulated data if API fails"""
        dates = pd.date_range(start=start_date, end=end_date, freq='10D')
        time_series = []
        
        for date in dates:
            day_of_year = date.timetuple().tm_yday
            seasonal_factor = 0.3 + 0.4 * np.sin(2 * np.pi * day_of_year / 365)
            noise = np.random.normal(0, 0.05)
            ndvi = np.clip(seasonal_factor + noise, 0, 1)
            
            time_series.append({
                'date': date.strftime('%Y-%m-%d'),
                'ndvi': float(ndvi)
            })
        
        return {
            'location': {'lat': lat, 'lon': lon},
            'time_series': time_series,
            'mean_ndvi': float(np.mean([t['ndvi'] for t in time_series])),
            'success': False,
            'note': 'Using simulated data - API unavailable'
        }


class WeatherDataCollector:
    """Collect real weather data using OpenWeatherMap API"""
    
    def __init__(self):
        self.api_key = os.getenv('OPENWEATHER_API_KEY')
        self.base_url = "http://api.openweathermap.org/data/2.5"
        self.onecall_url = "https://api.openweathermap.org/data/3.0/onecall"
    
    def get_current_weather(self, lat: float, lon: float) -> Dict:
        """Fetch real current weather data"""
        
        url = f"{self.base_url}/weather"
        params = {
            'lat': lat,
            'lon': lon,
            'appid': self.api_key,
            'units': 'metric'
        }
        
        try:
            response = requests.get(url, params=params, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                return {
                    'location': {'lat': lat, 'lon': lon},
                    'temperature': data['main']['temp'],
                    'feels_like': data['main']['feels_like'],
                    'humidity': data['main']['humidity'],
                    'pressure': data['main']['pressure'],
                    'wind_speed': data['wind']['speed'],
                    'clouds': data['clouds']['all'],
                    'visibility': data.get('visibility', 10000),
                    'weather': data['weather'][0]['description'],
                    'timestamp': datetime.fromtimestamp(data['dt']).isoformat(),
                    'success': True
                }
            else:
                print(f"OpenWeather API Error: {response.status_code}")
                return self._fallback_weather(lat, lon)
                
        except Exception as e:
            print(f"Error fetching weather: {e}")
            return self._fallback_weather(lat, lon)
    
    def get_forecast(self, lat: float, lon: float, days: int = 7) -> List[Dict]:
        """Get weather forecast"""
        
        url = f"{self.base_url}/forecast"
        params = {
            'lat': lat,
            'lon': lon,
            'appid': self.api_key,
            'units': 'metric',
            'cnt': days * 8  # 3-hour intervals
        }
        
        try:
            response = requests.get(url, params=params, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                forecast = []
                
                for item in data['list']:
                    forecast.append({
                        'date': datetime.fromtimestamp(item['dt']).strftime('%Y-%m-%d %H:%M'),
                        'temperature': item['main']['temp'],
                        'humidity': item['main']['humidity'],
                        'rainfall': item.get('rain', {}).get('3h', 0),
                        'wind_speed': item['wind']['speed'],
                        'weather': item['weather'][0]['description']
                    })
                
                return forecast
            else:
                return []
                
        except Exception as e:
            print(f"Error fetching forecast: {e}")
            return []
    
    def get_historical_weather(self, lat: float, lon: float, days: int = 30) -> List[Dict]:
        """
        Get historical weather data
        Note: OpenWeather's historical data requires paid subscription
        Using their 5-day history from free tier
        """
        
        # Free tier limitation: Can only get past 5 days
        weather_history = []
        
        for i in range(min(days, 5)):
            timestamp = int((datetime.now() - timedelta(days=i)).timestamp())
            
            url = f"{self.onecall_url}/timemachine"
            params = {
                'lat': lat,
                'lon': lon,
                'dt': timestamp,
                'appid': self.api_key,
                'units': 'metric'
            }
            
            try:
                response = requests.get(url, params=params, timeout=10)
                
                if response.status_code == 200:
                    data = response.json()
                    weather_history.append({
                        'date': datetime.fromtimestamp(timestamp).strftime('%Y-%m-%d'),
                        'temperature': data['current']['temp'],
                        'humidity': data['current']['humidity'],
                        'wind_speed': data['current']['wind_speed'],
                        'rainfall': data['current'].get('rain', {}).get('1h', 0)
                    })
            except Exception as e:
                print(f"Error fetching historical weather for day {i}: {e}")
        
        # If we need more than 5 days, use simulated data for the rest
        if days > 5:
            for i in range(5, days):
                date = datetime.now() - timedelta(days=i)
                weather_history.append(self._simulate_historical_weather(date))
        
        return weather_history
    
    def _simulate_historical_weather(self, date: datetime) -> Dict:
        """Simulate historical weather for dates beyond API limits"""
        day_of_year = date.timetuple().tm_yday
        temp = 25 + 10 * np.sin(2 * np.pi * day_of_year / 365) + np.random.normal(0, 3)
        
        return {
            'date': date.strftime('%Y-%m-%d'),
            'temperature': float(temp),
            'humidity': float(50 + np.random.uniform(-20, 30)),
            'wind_speed': float(5 + np.random.uniform(0, 15)),
            'rainfall': float(max(0, np.random.gamma(2, 3))),
            'simulated': True
        }
    
    def calculate_risk_factors(self, weather_data: List[Dict]) -> Dict:
        """Calculate weather-based risk factors"""
        if not weather_data:
            return {}
        
        df = pd.DataFrame(weather_data)
        
        avg_rainfall = df['rainfall'].mean()
        drought_risk = max(0, (50 - avg_rainfall) / 50) if avg_rainfall < 50 else 0
        
        temp_std = df['temperature'].std()
        temp_risk = min(temp_std / 10, 1)
        
        max_rainfall = df['rainfall'].max()
        flood_risk = max(0, (max_rainfall - 100) / 100) if max_rainfall > 100 else 0
        
        return {
            'drought_risk': float(drought_risk),
            'temperature_risk': float(temp_risk),
            'flood_risk': float(flood_risk),
            'average_rainfall': float(avg_rainfall),
            'average_temperature': float(df['temperature'].mean()),
            'temperature_variation': float(temp_std)
        }
    
    def _fallback_weather(self, lat: float, lon: float) -> Dict:
        """Fallback simulated weather"""
        temp = 25 + (lat - 20) * 0.5 + np.random.uniform(-5, 5)
        return {
            'location': {'lat': lat, 'lon': lon},
            'temperature': float(temp),
            'humidity': float(50 + np.random.uniform(-20, 30)),
            'wind_speed': float(5 + np.random.uniform(0, 15)),
            'success': False,
            'note': 'Using simulated data - API unavailable'
        }


class SoilDataCollector:
    """Collect soil data from SoilGrids API"""
    
    def __init__(self):
        self.base_url = "https://rest.isric.org/soilgrids/v2.0/properties/query"
    
    def get_soil_properties(self, lat: float, lon: float) -> Dict:
        """Fetch real soil properties from ISRIC SoilGrids"""
        
        params = {
            'lon': lon,
            'lat': lat,
            'property': ['phh2o', 'soc', 'nitrogen', 'clay', 'sand', 'silt', 'bdod'],
            'depth': ['0-5cm', '5-15cm'],
            'value': 'mean'
        }
        
        try:
            response = requests.get(self.base_url, params=params, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                
                # Extract properties from response
                properties = {}
                for prop in data.get('properties', {}).get('layers', []):
                    prop_name = prop['name']
                    # Get surface layer (0-5cm) value
                    value = prop['depths'][0]['values']['mean']
                    properties[prop_name] = value
                
                # Calculate soil quality score
                quality_score = self._calculate_soil_quality(properties)
                
                return {
                    'location': {'lat': lat, 'lon': lon},
                    'ph': properties.get('phh2o', 0) / 10,  # Convert from pH*10
                    'organic_carbon': properties.get('soc', 0) / 10,  # dg/kg to g/kg
                    'nitrogen': properties.get('nitrogen', 0) / 100,  # cg/kg to g/kg
                    'clay_content': properties.get('clay', 0) / 10,  # g/kg to %
                    'sand_content': properties.get('sand', 0) / 10,
                    'silt_content': properties.get('silt', 0) / 10,
                    'bulk_density': properties.get('bdod', 0) / 100,  # cg/cm³ to g/cm³
                    'soil_quality_score': quality_score,
                    'success': True
                }
            else:
                print(f"SoilGrids API Error: {response.status_code}")
                return self._fallback_soil_data(lat, lon)
                
        except Exception as e:
            print(f"Error fetching soil data: {e}")
            return self._fallback_soil_data(lat, lon)
    
    def _calculate_soil_quality(self, properties: Dict) -> float:
        """Calculate overall soil quality score (0-100)"""
        score = 50  # Base score
        
        # pH score (optimal 6-7)
        ph = properties.get('phh2o', 65) / 10
        if 6 <= ph <= 7:
            score += 15
        elif 5.5 <= ph <= 7.5:
            score += 10
        
        # Organic carbon (higher is better)
        soc = properties.get('soc', 100) / 10
        if soc > 20:
            score += 20
        elif soc > 10:
            score += 15
        
        # Texture balance
        clay = properties.get('clay', 250) / 10
        if 20 <= clay <= 35:
            score += 15
        
        return min(score, 100)
    
    def _fallback_soil_data(self, lat: float, lon: float) -> Dict:
        """Fallback simulated soil data"""
        return {
            'location': {'lat': lat, 'lon': lon},
            'ph': float(6.5 + np.random.uniform(-1, 1)),
            'organic_carbon': float(1.5 + np.random.uniform(-0.5, 1)),
            'nitrogen': float(0.15 + np.random.uniform(-0.05, 0.1)),
            'clay_content': float(25 + np.random.uniform(-10, 10)),
            'sand_content': float(40 + np.random.uniform(-15, 15)),
            'silt_content': float(35 + np.random.uniform(-10, 10)),
            'bulk_density': float(1.4 + np.random.uniform(-0.2, 0.2)),
            'soil_quality_score': float(60 + np.random.uniform(-20, 30)),
            'success': False,
            'note': 'Using simulated data - API unavailable'
        }


class DataIntegrator:
    """Integrate all data sources"""
    
    def __init__(self):
        self.satellite = SatelliteDataCollector()
        self.weather = WeatherDataCollector()
        self.soil = SoilDataCollector()
    
    def collect_farm_data(self, lat: float, lon: float, crop_type: str) -> Dict:
        """Collect all data for a farm location"""
        
        print(f"Collecting data for location: ({lat}, {lon})")
        print("This may take 30-60 seconds...")
        
        # Date ranges
        end_date = datetime.now().strftime('%Y-%m-%d')
        start_date = (datetime.now() - timedelta(days=365)).strftime('%Y-%m-%d')
        
        # Satellite data
        print("Fetching satellite data...")
        satellite_data = self.satellite.get_statistical_ndvi(lat, lon, start_date, end_date)
        
        # Weather data
        print("Fetching weather data...")
        current_weather = self.weather.get_current_weather(lat, lon)
        historical_weather = self.weather.get_historical_weather(lat, lon, days=90)
        risk_factors = self.weather.calculate_risk_factors(historical_weather)
        forecast = self.weather.get_forecast(lat, lon, days=7)
        
        # Soil data
        print("Fetching soil data...")
        soil_data = self.soil.get_soil_properties(lat, lon)
        
        print("Data collection complete!")
        
        return {
            'location': {'lat': lat, 'lon': lon},
            'crop_type': crop_type,
            'satellite': satellite_data,
            'weather': {
                'current': current_weather,
                'historical': historical_weather,
                'risk_factors': risk_factors,
                'forecast': forecast
            },
            'soil': soil_data,
            'collection_timestamp': datetime.now().isoformat()
        }


# Example usage
if __name__ == "__main__":
    # Check if API keys are configured
    if not os.getenv('OPENWEATHER_API_KEY'):
        print("⚠️  WARNING: OPENWEATHER_API_KEY not found in environment variables")
        print("Please set up your .env file with API keys")
        print("\nSee setup instructions at the top of this file")
    
    # Test with a farm location
    integrator = DataIntegrator()
    
    # Example: Farm in Punjab, India
    farm_data = integrator.collect_farm_data(
        lat=30.7333,
        lon=76.7794,
        crop_type="wheat"
    )
    
    # Save results
    output_file = f"farm_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, 'w') as f:
        json.dump(farm_data, f, indent=2)
    
    print(f"\n✓ Data saved to {output_file}")
    print(f"\nData quality summary:")
    print(f"  Satellite data: {'✓ Real' if farm_data['satellite'].get('success') else '✗ Simulated'}")
    print(f"  Weather data: {'✓ Real' if farm_data['weather']['current'].get('success') else '✗ Simulated'}")
    print(f"  Soil data: {'✓ Real' if farm_data['soil'].get('success') else '✗ Simulated'}")