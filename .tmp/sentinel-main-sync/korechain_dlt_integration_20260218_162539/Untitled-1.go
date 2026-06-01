summary := engine.PodStatusSummary(context.Background(), targets)
fmt.Println("Pod status summary:")
for status, count := range summary {
    fmt.Printf("  %s: %d\n", status, count)
}