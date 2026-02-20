import { BrowserRouter as Router, Routes, Route, Link } from 'react-router-dom'
import { Activity, MapPin, Search, Bitcoin, Radio, Shield, Network, BarChart3 } from 'lucide-react'
import Dashboard from './pages/Dashboard'
import SS7Exploitation from './pages/SS7Exploitation'
import CellularTracking from './pages/CellularTracking'
import OSINTProfile from './pages/OSINTProfile'
import BlockchainTracking from './pages/BlockchainTracking'
import Training from './pages/Training'
import Orchestration from './pages/Orchestration'
import Monitoring from './pages/Monitoring'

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
              <div className="flex space-x-4">
                <Link to="/" className="flex items-center px-3 py-2 rounded-md text-sm font-medium hover:bg-gray-700">
                  <Activity className="h-4 w-4 mr-2" />
                  Dashboard
                </Link>
                <Link to="/orchestration" className="flex items-center px-3 py-2 rounded-md text-sm font-medium hover:bg-gray-700">
                  <Network className="h-4 w-4 mr-2" />
                  Orchestration
                </Link>
                <Link to="/monitoring" className="flex items-center px-3 py-2 rounded-md text-sm font-medium hover:bg-gray-700">
                  <BarChart3 className="h-4 w-4 mr-2" />
                  Monitoring
                </Link>
                <Link to="/ss7" className="flex items-center px-3 py-2 rounded-md text-sm font-medium hover:bg-gray-700">
                  <Radio className="h-4 w-4 mr-2" />
                  SS7
                </Link>
                <Link to="/cellular" className="flex items-center px-3 py-2 rounded-md text-sm font-medium hover:bg-gray-700">
                  <MapPin className="h-4 w-4 mr-2" />
                  Cellular
                </Link>
                <Link to="/osint" className="flex items-center px-3 py-2 rounded-md text-sm font-medium hover:bg-gray-700">
                  <Search className="h-4 w-4 mr-2" />
                  OSINT
                </Link>
                <Link to="/blockchain" className="flex items-center px-3 py-2 rounded-md text-sm font-medium hover:bg-gray-700">
                  <Bitcoin className="h-4 w-4 mr-2" />
                  Blockchain
                </Link>
                <Link to="/training" className="flex items-center px-3 py-2 rounded-md text-sm font-medium hover:bg-gray-700">
                  Training
                </Link>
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
            <Route path="/training" element={<Training />} />
          </Routes>
        </main>
      </div>
    </Router>
  )
}

export default App
