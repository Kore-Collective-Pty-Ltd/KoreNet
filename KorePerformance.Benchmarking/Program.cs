using BenchmarkDotNet.Running;
using KorePerformance.Benchmarking.Benchmarks;

namespace KorePerformance.Benchmarking
{
    class Program
    {
        static void Main(string[] args)
        {
            Console.WriteLine("===========================================");
            Console.WriteLine("R.E.A.L. K.O.R.E. Performance Benchmarking");
            Console.WriteLine("Target: 47,800 TPS | 87ms Latency");
            Console.WriteLine("===========================================\n");

            var summary = BenchmarkRunner.Run<SettlementPerformanceBenchmark>();
            
            Console.WriteLine("\n===========================================");
            Console.WriteLine("Benchmark Complete");
            Console.WriteLine("===========================================");
        }
    }
}
