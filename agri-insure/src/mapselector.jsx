import React from 'react';
import { MapPin } from 'lucide-react';


const MapSelector = ({ farmLocation, setFarmLocation }) => {
  return (
    <div className="bg-white rounded-xl p-6 mb-6">
      <h3 className="text-lg font-bold text-gray-800 mb-4 flex items-center gap-2">
        <MapPin className="w-5 h-5 text-green-600" />
        Select Farm Location
      </h3>

      {/* Static OSM Map */}
      <div className="w-full h-96 border rounded-lg overflow-hidden">
        <iframe
          title="osm-map"
          width="100%"
          height="100%"
          frameBorder="0"
          scrolling="no"
          src="https://www.openstreetmap.org/export/embed.html?bbox=77.1%2C28.55%2C77.25%2C28.70&layer=mapnik&marker=28.6139%2C77.2090"
        ></iframe>
      </div>

      {/* Instructions */}
      <p className="mt-4 text-sm text-gray-700">
        Click the button below to open the map in OpenStreetMap.  
        Right-click → <b>"Show address"</b> → copy the coordinates manually.
      </p>

      <a
        href="https://www.openstreetmap.org/#map=12/28.6139/77.2090"
        target="_blank"
        rel="noopener noreferrer"
        className="mt-3 inline-block bg-green-600 text-white px-4 py-2 rounded-lg hover:bg-green-700"
      >
        Open Full Map
      </a>

      {/* Manual Latitude/Longitude inputs */}
      <div className="grid grid-cols-2 gap-4 mt-6">
        <div>
          <label className="text-sm font-semibold text-gray-700">Latitude</label>
          <input
            type="number"
            step="0.000001"
            value={farmLocation?.lat || ""}
            onChange={(e) =>
              setFarmLocation({ ...farmLocation, lat: parseFloat(e.target.value) })
            }
            className="w-full px-4 py-2 border rounded-lg"
            placeholder="Enter latitude"
          />
        </div>
        <div>
          <label className="text-sm font-semibold text-gray-700">Longitude</label>
          <input
            type="number"
            step="0.000001"
            value={farmLocation?.lng || ""}
            onChange={(e) =>
              setFarmLocation({ ...farmLocation, lng: parseFloat(e.target.value) })
            }
            className="w-full px-4 py-2 border rounded-lg"
            placeholder="Enter longitude"
          />
        </div>
      </div>
    </div>
  );
};

export default MapSelector;
