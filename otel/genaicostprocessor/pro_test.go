package genaicostprocessor

import (
	"context"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"sync/atomic"
	"testing"
	"time"

	"github.com/stretchr/testify/require"
	"go.opentelemetry.io/collector/component/componenttest"
	"go.opentelemetry.io/collector/config/configopaque"

	"github.com/Mattbusel/llm-prices/otel/genaicostprocessor/internal/metadatatest"
)

// A Pro /v1/prices response with one row the embedded table does not have.
const proResponse = `{"prices_as_of": "2099-01-01T05:00:00.000Z", "unit": "USD per 1M tokens", "count": 1, "models": [{"provider": "openai", "model": "pro-only-model", "aliases": [], "status": "listed", "input": 4, "output": 8}]}`

// proServer serves proResponse at /v1/prices to requests that carry key, and records the
// Authorization headers it saw.
func proServer(t *testing.T, key string) (*httptest.Server, *atomic.Value) {
	seen := &atomic.Value{}
	seen.Store("")
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		seen.Store(r.Header.Get("Authorization"))
		if r.URL.Path != "/v1/prices" {
			http.NotFound(w, r)
			return
		}
		if r.Header.Get("Authorization") != "Bearer "+key {
			w.WriteHeader(http.StatusUnauthorized)
			_, _ = w.Write([]byte(`{"error":"missing API key"}`))
			return
		}
		_, _ = w.Write([]byte(proResponse))
	}))
	t.Cleanup(srv.Close)
	old := proURL
	proURL = srv.URL + "/v1/prices"
	t.Cleanup(func() { proURL = old })
	return srv, seen
}

func startProcessor(t *testing.T, cfg *Config) *costProcessor {
	tel := componenttest.NewTelemetry()
	t.Cleanup(func() { require.NoError(t, tel.Shutdown(context.Background())) })
	p, err := newCostProcessor(cfg, metadatatest.NewSettings(tel).TelemetrySettings)
	require.NoError(t, err)
	require.NoError(t, p.start(context.Background(), componenttest.NewNopHost()))
	t.Cleanup(func() { _ = p.shutdown(context.Background()) })
	return p
}

func TestProKeyLoadsTheLiveFeed(t *testing.T) {
	_, seen := proServer(t, "lpp_live_test")
	cfg := createDefaultConfig()
	cfg.ProKey = "lpp_live_test"
	cfg.ReloadInterval = time.Hour
	require.NoError(t, cfg.Validate())
	p := startProcessor(t, cfg)

	require.Equal(t, "Bearer lpp_live_test", seen.Load())
	td := span("pro-only-model", 1_000_000, 1_000_000)
	_, err := p.processTraces(context.Background(), td)
	require.NoError(t, err)
	amount, ok := firstAttrs(td).Get(AttrLLMPricesCostAmount)
	require.True(t, ok, "a model only the Pro feed has is priced")
	require.InEpsilon(t, 12.0, amount.Double(), 1e-12)
}

func TestRejectedProKeyKeepsTheEmbeddedTable(t *testing.T) {
	proServer(t, "lpp_live_right")
	cfg := createDefaultConfig()
	cfg.ProKey = "lpp_live_wrong"
	require.NoError(t, cfg.Validate())
	p := startProcessor(t, cfg)

	td := span("gpt-4o", 1_000_000, 0)
	_, err := p.processTraces(context.Background(), td)
	require.NoError(t, err)
	_, ok := firstAttrs(td).Get(AttrLLMPricesCostAmount)
	require.True(t, ok, "the embedded table still prices spans")

	td = span("pro-only-model", 1, 1)
	_, err = p.processTraces(context.Background(), td)
	require.NoError(t, err)
	_, ok = firstAttrs(td).Get(AttrLLMPricesCostAmount)
	require.False(t, ok)
}

func TestProKeyIsOnlySentToTheProFeed(t *testing.T) {
	var auth atomic.Value
	auth.Store("")
	other := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		auth.Store(r.Header.Get("Authorization"))
		http.NotFound(w, r)
	}))
	t.Cleanup(other.Close)
	cfg := createDefaultConfig()
	cfg.ProKey = "lpp_live_secret"
	cfg.PricesURL = other.URL + "/prices.json"
	require.ErrorContains(t, cfg.Validate(), "pro_key is sent only to the llm-prices Pro feed")
}

func TestProConfigValidation(t *testing.T) {
	cfg := createDefaultConfig()
	cfg.PricesURL = "pro"
	require.ErrorContains(t, cfg.Validate(), "needs pro_key")

	cfg = createDefaultConfig()
	cfg.Source = SourceLiteLLM
	cfg.ProKey = "lpp_live_x"
	require.ErrorContains(t, cfg.Validate(), "pro_key")

	cfg = createDefaultConfig()
	cfg.ProKey = "lpp_live_x"
	cfg.PricesURL = "pro"
	cfg.ReloadInterval = time.Hour
	require.NoError(t, cfg.Validate())
	require.Equal(t, proURL, cfg.tableURL())
	require.Nil(t, cfg.publicKey(), "the Pro feed is not checked against the release key")
}

func TestProTableTakesTheDateFromPricesAsOf(t *testing.T) {
	b, err := proTable([]byte(proResponse))
	require.NoError(t, err)
	require.Contains(t, string(b), `"generated":"2099-01-01"`)
	_, err = proTable([]byte(`{"error":"x"}`))
	require.Error(t, err)
}

// TestLiveProFeed runs against prices.tensorust.com when LLM_PRICES_KEY is set.
func TestLiveProFeed(t *testing.T) {
	key := os.Getenv("LLM_PRICES_KEY")
	if key == "" {
		t.Skip("LLM_PRICES_KEY not set")
	}
	cfg := createDefaultConfig()
	cfg.ProKey = configopaque.String(key)
	p := startProcessor(t, cfg)
	box := p.source.Load()
	require.NotNil(t, box)
	lp, ok := box.s.(llmPricesSource)
	require.True(t, ok)
	require.Greater(t, lp.table.Len(), 100)
	require.True(t, strings.HasPrefix(lp.pricingVersion(), "sha256:"))
	t.Logf("live Pro table: %d rows, generated %s, %s", lp.table.Len(), lp.table.Generated(), lp.pricingVersion())
}
