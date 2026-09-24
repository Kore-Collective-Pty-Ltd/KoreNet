import { BrowserRouter as Router, Routes, Route, Link } from 'react-router-dom'
import { Activity, MapPin, Search, Bitcoin, Radio, Shield, Network, BarChart3, Satellite, Globe, Eye, Anchor, Crosshair, Crown, Star, Dog } from 'lucide-react'
import Dashboard from './pages/Dashboard'
import SS7Exploitation from './pages/SS7Exploitation'
import CellularTracking from './pages/CellularTracking'
import OSINTProfile from './pages/OSINTProfile'
import BlockchainTracking from './pages/BlockchainTracking'
import Training from './pages/Training'
import Orchestration from './pages/Orchestration'
import Monitoring from './pages/Monitoring'
import SentinelIntegration from './pages/SentinelIntegration'
import KoreMeshIntegration from './pages/KoreMeshIntegration'
import QuantumSatelliteMesh from './pages/QuantumSatelliteMesh'
import MASSIntegration from './pages/MASSIntegration'
import BenhiiIntegration from './pages/BenhiiIntegration'
import AdmiralTogoIntegration from './pages/AdmiralTogoIntegration'
import CaptainBentonIntegration from './pages/CaptainBentonIntegration'
import KingKongIntegration from './pages/KingKongIntegration'
import GeneralBenjiiIntegration from './pages/GeneralBenjiiIntegration'
import HachikoIntegration from './pages/HachikoIntegration'

function App() {
  return (
    <Router>
      <div className="min-h-screen bg-gray-900 text-white">
        <nav className="bg-gray-800 border-b border-gray-700">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="flex items-center justify-between h-16">
              <div className="flex items-center">
                <Shield className="h-8 w-8 text-blue-500" />
                <span className="ml-2 text-xl font-bold">Inspector Gadget</span>
                <span className="ml-2 text-sm text-gray-400">v7.7.7</span>
              </div>
              <div className="flex flex-wrap gap-1">
                <Link to="/" className="flex items-center px-2 py-1 rounded-md text-xs font-medium hover:bg-gray-700"><Activity className="h-3 w-3 mr-1" />Dashboard</Link>
                <Link to="/orchestration" className="flex items-center px-2 py-1 rounded-md text-xs font-medium hover:bg-gray-700"><Network className="h-3 w-3 mr-1" />Orchestration</Link>
                <Link to="/monitoring" className="flex items-center px-2 py-1 rounded-md text-xs font-medium hover:bg-gray-700"><BarChart3 className="h-3 w-3 mr-1" />Monitoring</Link>
                <Link to="/ss7" className="flex items-center px-2 py-1 rounded-md text-xs font-medium hover:bg-gray-700"><Radio className="h-3 w-3 mr-1" />SS7</Link>
                <Link to="/cellular" className="flex items-center px-2 py-1 rounded-md text-xs font-medium hover:bg-gray-700"><MapPin className="h-3 w-3 mr-1" />Cellular</Link>
                <Link to="/osint" className="flex items-center px-2 py-1 rounded-md text-xs font-medium hover:bg-gray-700"><Search className="h-3 w-3 mr-1" />OSINT</Link>
                <Link to="/blockchain" className="flex items-center px-2 py-1 rounded-md text-xs font-medium hover:bg-gray-700"><Bitcoin className="h-3 w-3 mr-1" />Blockchain</Link>
                <Link to="/sentinel" className="flex items-center px-2 py-1 rounded-md text-xs font-medium hover:bg-gray-700"><Eye className="h-3 w-3 mr-1" />Sentinel</Link>
                <Link to="/koremesh" className="flex items-center px-2 py-1 rounded-md text-xs font-medium hover:bg-gray-700"><Globe className="h-3 w-3 mr-1" />KoreMesh</Link>
                <Link to="/quantum-satellite" className="flex items-center px-2 py-1 rounded-md text-xs font-medium hover:bg-gray-700"><Satellite className="h-3 w-3 mr-1" />QSM</Link>
                <Link to="/mass" className="flex items-center px-2 py-1 rounded-md text-xs font-medium hover:bg-gray-700"><Crosshair className="h-3 w-3 mr-1" />MASS</Link>
                <Link to="/benhii" className="flex items-center px-2 py-1 rounded-md text-xs font-medium hover:bg-gray-700">Benhii</Link>
                <Link to="/admiral-togo" className="flex items-center px-2 py-1 rounded-md text-xs font-medium hover:bg-gray-700"><Anchor className="h-3 w-3 mr-1" />Adm. Togo</Link>
                <Link to="/captain-benton" className="flex items-center px-2 py-1 rounded-md text-xs font-medium hover:bg-gray-700">Cpt. Benton</Link>
                <Link to="/king-kong" className="flex items-center px-2 py-1 rounded-md text-xs font-medium hover:bg-gray-700"><Crown className="h-3 w-3 mr-1" />King Kong</Link>
                <Link to="/general-benjii" className="flex items-center px-2 py-1 rounded-md text-xs font-medium hover:bg-gray-700"><Star className="h-3 w-3 mr-1" />Gen. Benjii</Link>
                <Link to="/hachiko" className="flex items-center px-2 py-1 rounded-md text-xs font-medium hover:bg-gray-700"><Dog className="h-3 w-3 mr-1" />Hachiko</Link>
                <Link to="/training" className="flex items-center px-2 py-1 rounded-md text-xs font-medium hover:bg-gray-700">Training</Link>
              </div>
            </div>
          </div>
        </nav>

        <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/orchestration" element={<Orchestration />} />
            <Route path="/monitoring" element={<Monitoring />} />
            <Route path="/ss7" element={<SS7Exploitation />} />
            <Route path="/cellular" element={<CellularTracking />} />
            <Route path="/osint" element={<OSINTProfile />} />
            <Route path="/blockchain" element={<BlockchainTracking />} />
            <Route path="/sentinel" element={<SentinelIntegration />} />
            <Route path="/koremesh" element={<KoreMeshIntegration />} />
            <Route path="/quantum-satellite" element={<QuantumSatelliteMesh />} />
            <Route path="/mass" element={<MASSIntegration />} />
            <Route path="/benhii" element={<BenhiiIntegration />} />
            <Route path="/admiral-togo" element={<AdmiralTogoIntegration />} />
            <Route path="/captain-benton" element={<CaptainBentonIntegration />} />
            <Route path="/king-kong" element={<KingKongIntegration />} />
            <Route path="/general-benjii" element={<GeneralBenjiiIntegration />} />
            <Route path="/hachiko" element={<HachikoIntegration />} />
            <Route path="/training" element={<Training />} />
          </Routes>
        </main>
      </div>
    </Router>
  )
}

export default App
