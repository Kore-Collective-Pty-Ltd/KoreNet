import { useState } from 'react'
import { Bitcoin, Send } from 'lucide-react'
import { securityApiCall, DEFAULT_SECURITY_CONFIG } from '../lib/lickSecurity'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'https://gadget.korenet.cloud/api/v1'

export default function BlockchainTracking() {
  const [transactionHash, setTransactionHash] = useState('')
  const [blockchain, setBlockchain] = useState('Ethereum')
  const [result, setResult] = useState<any>(null)
  const [loading, setLoading] = useState(false)

  const handleTrack = async () => {
    setLoading(true)
    try {
      const response = await securityApiCall(
        API_BASE_URL,
        'InspectorGadget/blockchain/track',
        {
          transactionHash,
          blockchain,
          walletAddress: null,
          trackMixing: true,
          depthLevels: 5
        },
        { ...DEFAULT_SECURITY_CONFIG, variant: 'uv', uvMode: 'enhanced' }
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
          <Bitcoin className="h-8 w-8 mr-3 text-yellow-500" />
          Multi-Blockchain Cryptocurrency Tracking
        </h1>
        <p className="text-gray-400 mt-2">
          Track transactions across multiple blockchains with mixing detection and wallet analysis
        </p>
      </div>

      <div className="bg-gray-800 rounded-lg p-6 border border-gray-700">
        <h2 className="text-xl font-semibold mb-4">Tracking Parameters</h2>
        
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium mb-2">Transaction Hash</label>
            <input
              type="text"
              value={transactionHash}
              onChange={(e) => setTransactionHash(e.target.value)}
              placeholder="0x..."
              className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 focus:outline-none focus:border-blue-500 font-mono text-sm"
            />
          </div>

          <div>
            <label className="block text-sm font-medium mb-2">Blockchain</label>
            <select
              value={blockchain}
              onChange={(e) => setBlockchain(e.target.value)}
              className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 focus:outline-none focus:border-blue-500"
            >
              <option value="Ethereum">Ethereum</option>
              <option value="Bitcoin">Bitcoin</option>
              <option value="Polygon">Polygon</option>
              <option value="BSC">Binance Smart Chain</option>
              <option value="Avalanche">Avalanche</option>
              <option value="Arbitrum">Arbitrum</option>
              <option value="Optimism">Optimism</option>
              <option value="Solana">Solana</option>
            </select>
          </div>

          <button
            onClick={handleTrack}
            disabled={loading || !transactionHash}
            className="w-full bg-yellow-600 hover:bg-yellow-700 disabled:bg-gray-600 text-white font-semibold py-3 px-6 rounded-lg flex items-center justify-center transition-colors"
          >
            {loading ? (
              'Tracking...'
            ) : (
              <>
                <Send className="h-5 w-5 mr-2" />
                Track Transaction
              </>
            )}
          </button>
        </div>
      </div>

      {result && result.success && (
        <div className="bg-gray-800 rounded-lg p-6 border border-yellow-700">
          <h2 className="text-xl font-semibold mb-4">Tracking Results</h2>
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-4">
              <div>
                <span className="font-medium">Transaction ID:</span>
                <div className="text-sm font-mono text-gray-400 break-all">{result.transactionId}</div>
              </div>
              <div>
                <span className="font-medium">Total Value:</span>
                <div className="text-2xl font-bold text-yellow-500">${result.totalValueUSD?.toLocaleString()}</div>
              </div>
            </div>

            {result.mixingDetected && (
              <div className="bg-red-900 bg-opacity-30 border border-red-700 rounded px-4 py-3">
                <span className="font-bold text-red-500">⚠ Mixing Detected</span>
                <p className="text-sm mt-1">This transaction shows signs of cryptocurrency mixing services</p>
              </div>
            )}

            {result.riskFlags && result.riskFlags.length > 0 && (
              <div>
                <span className="font-medium block mb-2">Risk Flags:</span>
                <div className="space-y-1">
                  {result.riskFlags.map((flag: string, index: number) => (
                    <div key={index} className="bg-yellow-900 bg-opacity-30 border border-yellow-700 rounded px-3 py-2 text-sm">
                      {flag}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {result.relatedWallets && result.relatedWallets.length > 0 && (
              <div>
                <span className="font-medium block mb-2">Related Wallets ({result.relatedWallets.length}):</span>
                <div className="bg-gray-900 p-4 rounded max-h-48 overflow-auto">
                  {result.relatedWallets.map((wallet: string, index: number) => (
                    <div key={index} className="font-mono text-xs text-gray-400 py-1">
                      {wallet}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {result.transactionGraph && result.transactionGraph.length > 0 && (
              <div>
                <span className="font-medium block mb-2">Transaction Graph:</span>
                <div className="space-y-2">
                  {result.transactionGraph.map((tx: any, index: number) => (
                    <div key={index} className="bg-gray-900 p-3 rounded">
                      <div className="flex items-center justify-between mb-2">
                        <span className="text-xs text-gray-500">Transaction {index + 1}</span>
                        <span className="font-bold text-yellow-500">{tx.amount} {tx.blockchain}</span>
                      </div>
                      <div className="text-xs space-y-1">
                        <div className="flex">
                          <span className="text-gray-500 w-16">From:</span>
                          <span className="font-mono text-gray-400 break-all">{tx.fromAddress}</span>
                        </div>
                        <div className="flex">
                          <span className="text-gray-500 w-16">To:</span>
                          <span className="font-mono text-gray-400 break-all">{tx.toAddress}</span>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
