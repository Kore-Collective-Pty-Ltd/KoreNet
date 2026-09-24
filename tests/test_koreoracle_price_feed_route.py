from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "Tools" / "mcp-koreoracle-server" / "src" / "index.ts"


def test_single_price_feed_uses_query_safe_batch_route() -> None:
    text = SOURCE.read_text(encoding="utf-8")
    start = text.index("'koreoracle_getPriceFeed'")
    end = text.index("'koreoracle_getMultiplePriceFeeds'", start)
    implementation = text[start:end]

    assert "new URLSearchParams({ pair: assetPair })" in implementation
    assert "`/api/v1/price-feed/batch?${params}`" in implementation
    assert "applyConsensus(raw.feeds?.[assetPair], correlationId)" in implementation
    assert (
        "JSON.stringify({ assetPair, ...consensus, correlationId })" in implementation
    )
    assert "raw.feeds?.[assetPair]?.samples" not in implementation
    assert "encodeURIComponent(assetPair)}/samples" not in implementation
