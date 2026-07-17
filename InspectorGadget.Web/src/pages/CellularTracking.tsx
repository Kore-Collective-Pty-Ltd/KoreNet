import { useState } from 'react'
import { MapPin, Send } from 'lucide-react'
import { MapContainer, TileLayer, Marker, Popup } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'
import { securityApiCall, DEFAULT_SECURITY_CONFIG } from '../lib/lickSecurity'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'https://gadget.korenet.cloud/api/v1'

export default function CellularTracking() {
  const [phoneNumber, setPhoneNumber] = useState('')
  const [identityNumber, setIdentityNumber] = useState('')
  const [result, setResult] = useState<any>(null)
  const [loading, setLoading] = useState(false)

  const handleTrack = async () => {
    setLoading(true)
    try {
      const response = await securityApiCall(
        API_BASE_URL,
        'InspectorGadget/cellular/track',
        {
          phoneNumber,
          identityNumber: identityNumber || null,
          trackingMethod: 'Triangulation',
          realTime: true
        },
        { ...DEFAULT_SECURITY_CONFIG, variant: 'uv', uvMode: 'military' }
      )
      setResult(response.data)
    } catch (error: any) {
      setResult({ success: false, message: error.message || error.data?.error || 'Request failed' })
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold flex items-center">
          <MapPin className="h-8 w-8 mr-3 text-green-500" />
          Cellular Device Geolocation
        </h1>
        <p className="text-gray-400 mt-2">
          Real-time device tracking using phone numbers, identity numbers, and network triangulation
        </p>
      </div>

      <div className="bg-gray-800 rounded-lg p-6 border border-gray-700">
        <h2 className="text-xl font-semibold mb-4">Tracking Parameters</h2>
        
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium mb-2">Phone Number</label>
            <input
              type="text"
              value={phoneNumber}
              onChange={(e) => setPhoneNumber(e.target.value)}
              placeholder="+27 XX XXX XXXX"
              className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 focus:outline-none focus:border-blue-500"
            />
          </div>

          <div>
            <label className="block text-sm font-medium mb-2">Identity Number (Optional)</label>
            <input
              type="text"
              value={identityNumber}
              onChange={(e) => setIdentityNumber(e.target.value)}
              placeholder="ID Number"
              className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 focus:outline-none focus:border-blue-500"
            />
          </div>

          <button
            onClick={handleTrack}
            disabled={loading || !phoneNumber}
            className="w-full bg-green-600 hover:bg-green-700 disabled:bg-gray-600 text-white font-semibold py-3 px-6 rounded-lg flex items-center justify-center transition-colors"
          >
            {loading ? (
              'Tracking...'
            ) : (
              <>
                <Send className="h-5 w-5 mr-2" />
                Track Device
              </>
            )}
          </button>
        </div>
      </div>

      {result && result.success && (
        <div className="bg-gray-800 rounded-lg p-6 border border-green-700">
          <h2 className="text-xl font-semibold mb-4">Location Result</h2>
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-4">
              <div>
                <span className="font-medium">Latitude:</span> {result.latitude?.toFixed(6)}
              </div>
              <div>
                <span className="font-medium">Longitude:</span> {result.longitude?.toFixed(6)}
              </div>
              <div>
                <span className="font-medium">Accuracy:</span> {result.accuracyMeters?.toFixed(2)}m
              </div>
              <div>
                <span className="font-medium">Location:</span> {result.locationDescription}
              </div>
            </div>
            
            {result.baseStations && result.baseStations.length > 0 && (
              <div>
                <span className="font-medium block mb-2">Base Stations:</span>
                <div className="flex flex-wrap gap-2">
                  {result.baseStations.map((bs: string) => (
                    <span key={bs} className="bg-gray-700 px-3 py-1 rounded-full text-sm">
                      {bs}
                    </span>
                  ))}
                </div>
              </div>
            )}

            <div className="h-96 rounded-lg overflow-hidden">
              <MapContainer
                center={[result.latitude, result.longitude]}
                zoom={15}
                style={{ height: '100%', width: '100%' }}
              >
                <TileLayer
                  url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                  attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
                />
                <Marker position={[result.latitude, result.longitude]}>
                  <Popup>
                    Target Location<br />
                    Accuracy: {result.accuracyMeters?.toFixed(2)}m
                  </Popup>
                </Marker>
              </MapContainer>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
