package llmprices

import (
	"encoding/json"
	"math"
	"os"
	"regexp"
	"strings"
	"testing"
)

// Ports of the Python package's tests (python/tests), which port the Rust crate's: every id
// form those resolve must resolve to the same row here, and costs must match.

func mustLookup(t *testing.T, id string) Price {
	t.Helper()
	p, ok := Lookup(id)
	if !ok {
		t.Fatalf("Lookup(%q) found nothing", id)
	}
	return p
}

func f(v *float64) float64 {
	if v == nil {
		return math.NaN()
	}
	return *v
}

func near(a, b float64) bool { return math.Abs(a-b) <= 1e-12*math.Max(1, math.Abs(b)) }

func TestEmbeddedTableMatchesPricesJSON(t *testing.T) {
	root, err := os.ReadFile("../prices.json")
	if err != nil {
		t.Skip("not in the llm-prices repository:", err)
	}
	if string(root) != string(pricesJSON) {
		t.Fatal("go/prices.json differs from prices.json (run node scripts/build.mjs)")
	}
}

func TestEveryRowHasASourceAndDate(t *testing.T) {
	var doc struct{ Models []json.RawMessage }
	if err := json.Unmarshal(pricesJSON, &doc); err != nil {
		t.Fatal(err)
	}
	all := All()
	if len(all) != len(doc.Models) || len(all) < 50 {
		t.Fatalf("%d rows loaded, prices.json has %d", len(all), len(doc.Models))
	}
	date := regexp.MustCompile(`^\d{4}-\d{2}-\d{2}$`)
	for _, p := range all {
		if !strings.HasPrefix(p.SourceURL, "https://") || !date.MatchString(p.Checked) {
			t.Errorf("%s/%s: source %q checked %q", p.Provider, p.Model, p.SourceURL, p.Checked)
		}
	}
	if !date.MatchString(Generated) {
		t.Errorf("Generated = %q", Generated)
	}
}

func TestLookups(t *testing.T) {
	if got := f(mustLookup(t, "claude-opus-5-5").Input); got != 4.0 {
		t.Errorf("claude-opus-5-5 input = %v", got)
	}
	for id, want := range map[string]string{
		"us.anthropic.claude-sonnet-4-20250514-v1:0": "anthropic.claude-sonnet-4-20250514-v1:0",
		"us.anthropic.claude-sonnet-4-20250514-v2:0": "claude-sonnet-4-20250514",
		"claude-opus-4-1@20250805":                   "claude-opus-4-1-20250805",
		"claude-haiku-4-5-20251001":                  "claude-haiku-4-5",
		"deepseek-v4-flash":                          "deepseek-flash",
		"gpt-4o-2024-08-06":                          "gpt-4o",
		"gpt-4o-2024-05-13":                          "gpt-4o-2024-05-13",
		"gpt-4o-2024-11-20":                          "gpt-4o",
		"openai/gpt-4o-2024-11-20":                   "gpt-4o",
		"azure/gpt-4.1-2025-04-14":                   "gpt-4.1",
		"o3-2025-04-16":                              "o3",
		"gpt-4o-mini-2024-07-18":                     "gpt-4o-mini",
		"gpt-5-2025-08-07":                           "gpt-5",
		"mistral-large-latest":                       "mistral-large-4",
		"mistral-small-latest":                       "mistral-small-2603",
		"codestral-latest":                           "codestral-2508",
		"grok-4.7-latest":                            "grok-4.7",
		"xai/grok-4.3-latest":                        "grok-4.3",
		"claude-3-5-haiku-latest":                    "claude-3-5-haiku-20241022",
		"claude-opus-5-5-latest":                     "claude-opus-5-5",
		"  GPT-4o  ":                                 "gpt-4o",
	} {
		if got := mustLookup(t, id).Model; got != want {
			t.Errorf("Lookup(%q).Model = %q, want %q", id, got, want)
		}
	}
	if got := f(mustLookup(t, "models/gemini-2.5-pro").Output); got != 10.0 {
		t.Errorf("gemini-2.5-pro output = %v", got)
	}
	if f(mustLookup(t, "gpt-4o-2024-05-13").Input) != 5.0 || f(mustLookup(t, "gpt-4o").Input) != 2.5 {
		t.Error("dated gpt-4o row is not its own answer")
	}
}

func TestUnknownIDsDoNotResolve(t *testing.T) {
	for _, id := range []string{"", "   ", "not-a-model", "anthropic/", "claude", "gpt", "models/", "groq/", "-latest", "latest", "2024-08-06"} {
		if p, ok := Lookup(id); ok {
			t.Errorf("Lookup(%q) = %s/%s", id, p.Provider, p.Model)
		}
	}
}

var undatedRe = regexp.MustCompile(`^(.*)-(20\d{6})$`)

func undated(id string) string {
	if m := undatedRe.FindStringSubmatch(id); m != nil {
		return m[1]
	}
	return id
}

func same(a, b Price) bool { return a.Provider == b.Provider && a.Model == b.Model }

// bedrockClaude returns Bedrock's own Claude row when form (without a bedrock/ path) is one of
// its exact ids: those ids get Bedrock's regional or global price, not Anthropic's list price.
func bedrockClaude(form string) (Price, bool) {
	f := strings.TrimPrefix(strings.ToLower(form), "bedrock/")
	for _, q := range Bedrock.Rows() {
		if !strings.HasPrefix(q.Model, "anthropic.") && !strings.HasPrefix(q.Model, "global.anthropic.") {
			continue
		}
		for _, m := range ids(&q) {
			if strings.EqualFold(m, f) {
				return q, true
			}
		}
	}
	return Price{}, false
}

// expected is the row a form of p's id should reach: p, or Bedrock's Claude row for an exact
// Bedrock id.
func expected(form string, p Price) Price {
	if p.Provider == "anthropic" {
		if q, ok := bedrockClaude(form); ok {
			return q
		}
	}
	return p
}

func TestAnthropicIDForms(t *testing.T) {
	for _, p := range Anthropic.Rows() {
		for _, id := range ids(&p) {
			base := undated(id)
			date := "20990101"
			if base != id {
				date = id[len(base)+1:]
			}
			forms := []string{
				base, base + "-20990101", "anthropic/" + base + "-20990101", base + "-latest",
				base + "@" + date, "vertex_ai/" + base + "@" + date,
			}
			for _, region := range []string{"", "us.", "eu.", "apac.", "jp.", "au.", "ca.", "global."} {
				forms = append(forms, region+"anthropic."+id+"-v1:0", region+"anthropic."+id+"-v2:0")
			}
			for _, form := range forms {
				if got, ok := Lookup(form); !ok || !same(got, expected(form, p)) {
					t.Errorf("Lookup(%q) = %s, want %s", form, got.Model, expected(form, p).Model)
				}
			}
			form := "us.anthropic." + id + "-v1:0"
			if got, ok := Bedrock.Lookup(form); !ok || !same(got, expected(form, p)) {
				t.Errorf("Bedrock.Lookup(%q) = %s", form, got.Model)
			}
			if got, ok := LookupProvider("vertex_ai", base+"@"+date); !ok || !same(got, p) {
				t.Errorf("vertex_ai %q = %s", base+"@"+date, got.Model)
			}
		}
	}
}

func TestEveryIDResolvesUnderItsProvider(t *testing.T) {
	for _, p := range All() {
		for _, id := range ids(&p) {
			for _, form := range []string{id, strings.ToUpper(id), id + "-2099-01-01"} {
				got, ok := LookupProvider(p.Provider, form)
				if q, isClaude := bedrockClaude(id); isClaude && same(q, p) && form == id+"-2099-01-01" {
					// Bedrock's Claude rows only match their exact ids; other spellings get
					// Anthropic's list price.
					if ok && got.Provider != "anthropic" {
						t.Errorf("LookupProvider(%q, %q) = %s/%s, want Anthropic's row or nothing", p.Provider, form, got.Provider, got.Model)
					}
					continue
				}
				if !ok || !same(got, p) {
					t.Errorf("LookupProvider(%q, %q) = %s/%s, want %s", p.Provider, form, got.Provider, got.Model, p.Model)
				}
			}
			if got, ok := Lookup(p.Provider + "/" + id); !ok || !same(got, p) {
				t.Errorf("Lookup(%q) = %s/%s", p.Provider+"/"+id, got.Provider, got.Model)
			}
		}
	}
}

func TestProviderLookupKeepsHostsApart(t *testing.T) {
	groq, _ := LookupProvider("groq", "openai/gpt-oss-120b")
	together, _ := LookupProvider("together_ai", "openai/gpt-oss-120b")
	fireworks, _ := LookupProvider("fireworks", "accounts/fireworks/models/gpt-oss-120b")
	if groq.Provider != "groq" || together.Provider != "together" || fireworks.Provider != "fireworks" {
		t.Fatalf("got %q %q %q", groq.Provider, together.Provider, fireworks.Provider)
	}
	if f(groq.CacheRead) != 0.075 || together.CacheRead != nil || f(fireworks.CacheRead) != 0.015 {
		t.Error("cache read prices of the gpt-oss-120b hosts")
	}
	for _, c := range [][2]string{
		{"openai", "openai/gpt-oss-120b"}, {"openai", "gpt-oss-120b"}, {"anthropic", "gpt-4o"},
		{"groq", "claude-sonnet-4-6"}, {"together", "gpt-4o"}, {"bedrock", "gpt-4o"},
		{"azure", "claude-sonnet-4-6"}, {"vertex", "mistral-large-4"}, {"bedrock", "deepseek-flash"},
		{"acme", "gpt-4o"}, {"groq", "llama-3.3-70b-versatile"}, {"bedrock", "mistral.mistral-large-2407-v1:0"},
		{"deepseek", "gpt-4o"}, {"ollama", "llama3"}, {"huggingface", "deepseek-ai/DeepSeek-V4-Pro"},
	} {
		if p, ok := LookupProvider(c[0], c[1]); ok {
			t.Errorf("LookupProvider(%q, %q) = %s/%s, want nothing", c[0], c[1], p.Provider, p.Model)
		}
	}
	for _, c := range [][3]string{
		{"fireworks_ai", "fireworks_ai/accounts/fireworks/models/gpt-oss-120b", "fireworks"},
		{"bedrock", "claude-sonnet-4-6", "anthropic"},
		{"vertex", "gemini-2.5-pro", "google"},
		{"azure", "gpt-4o", "openai"},
		// OpenRouter's own row (its model list) when it lists the model.
		{"openrouter", "deepseek/deepseek-r1-0528", "openrouter"},
		{"bedrock", "us.deepseek.r1-v1:0", "bedrock"},
		{"perplexity", "sonar", "perplexity"},
		{"together", "moonshotai/Kimi-K3", "together"},
		{"fireworks", "accounts/fireworks/models/kimi-k3", "fireworks"},
		{"bedrock", "global.anthropic.claude-opus-4-5-20251101-v1:0", "bedrock"},
		{"bedrock", "claude-opus-4-5", "anthropic"},
	} {
		if p, ok := LookupProvider(c[0], c[1]); !ok || p.Provider != c[2] {
			t.Errorf("LookupProvider(%q, %q).Provider = %q, want %q", c[0], c[1], p.Provider, c[2])
		}
	}
}

func TestCostCallbackCases(t *testing.T) {
	for _, c := range []struct {
		provider, model, wantProvider, wantModel string
		in, out                                  float64
	}{
		{"openai", "gpt-4o", "openai", "gpt-4o", 2.5, 10},
		{"openai", "gpt-4o-2024-05-13", "openai", "gpt-4o-2024-05-13", 5, 15},
		{"anthropic", "claude-sonnet-4-5", "anthropic", "claude-sonnet-4-5-20250929", 3, 15},
		{"google_genai", "gemini-2.5-flash", "google", "gemini-2.5-flash", 0.3, 2.5},
		{"google_vertexai", "gemini-2.5-pro", "google", "gemini-2.5-pro", 1.25, 10},
		{"deepseek", "deepseek-chat", "deepseek", "deepseek-flash", 0.3, 1.2},
		{"deepseek", "deepseek-reasoner", "deepseek", "deepseek-flash", 0.3, 1.2},
		{"mistralai", "mistral-large-latest", "mistral", "mistral-large-4", 0.7, 2.1},
		{"xai", "grok-4.7", "xai", "grok-4.7", 2, 6},
		{"groq", "openai/gpt-oss-120b", "groq", "openai/gpt-oss-120b", 0.15, 0.6},
		{"together", "openai/gpt-oss-120b", "together", "openai/gpt-oss-120b", 0.15, 0.6},
		{"fireworks", "accounts/fireworks/models/gpt-oss-120b", "fireworks", "accounts/fireworks/models/gpt-oss-120b", 0.15, 0.6},
		{"cohere", "command-r-plus-08-2024", "cohere", "command-r-plus-08-2024", 2.5, 10},
		{"bedrock", "anthropic.claude-haiku-4-5-20251001-v1:0", "bedrock", "anthropic.claude-haiku-4-5-20251001-v1:0", 1.1, 5.5},
		{"bedrock", "global.anthropic.claude-haiku-4-5-20251001-v1:0", "bedrock", "global.anthropic.claude-haiku-4-5-20251001-v1:0", 1, 5},
		{"bedrock", "claude-haiku-4-5", "anthropic", "claude-haiku-4-5", 1, 5},
		{"bedrock_converse", "us.anthropic.claude-sonnet-4-20250514-v1:0", "bedrock", "anthropic.claude-sonnet-4-20250514-v1:0", 3, 15},
		{"azure_openai", "gpt-4o-mini", "openai", "gpt-4o-mini", 0.15, 0.6},
	} {
		p, ok := LookupProvider(c.provider, c.model)
		if !ok || p.Provider != c.wantProvider || p.Model != c.wantModel || f(p.Input) != c.in || f(p.Output) != c.out {
			t.Errorf("LookupProvider(%q, %q) = %s/%s %v/%v", c.provider, c.model, p.Provider, p.Model, f(p.Input), f(p.Output))
			continue
		}
		if in, _ := p.InputPerToken(); !near(in, c.in/1e6) {
			t.Errorf("%s InputPerToken = %v", c.model, in)
		}
		if out, _ := p.OutputPerToken(); !near(out, c.out/1e6) {
			t.Errorf("%s OutputPerToken = %v", c.model, out)
		}
	}
	emb, _ := LookupProvider("openai", "text-embedding-3-small")
	if _, ok := emb.OutputPerToken(); ok {
		t.Error("embedding model has an output price")
	}
	if _, ok := Cost("text-embedding-3-small", 10, 0); ok {
		t.Error("Cost on an embedding model")
	}
}

func TestProviderNames(t *testing.T) {
	for name, want := range map[string]Provider{
		"fireworks_ai": Fireworks, "x-ai": XAI, "open_router": OpenRouter, "google_genai": Google,
		"google_vertexai": Vertex, "bedrock_converse": Bedrock, "google-generativeai": Google,
		"azure_ai_foundry": Azure, "GroqCloud": Groq, "cohere_ai": Cohere, " Together AI ": Together,
		"vertex_ai": Vertex, "gemini": Google, "claude": Anthropic, "grok": XAI,
	} {
		if got, ok := ParseProvider(name); !ok || got != want {
			t.Errorf("ParseProvider(%q) = %q, want %q", name, got, want)
		}
	}
	for _, bad := range []string{"", "deepseek-ai", "meta-llama", "qwen", "ollama", "huggingface", "a-very-long-provider-name-that-is-not-real"} {
		if got, ok := ParseProvider(bad); ok {
			t.Errorf("ParseProvider(%q) = %q", bad, got)
		}
	}
	n := 0
	for _, p := range Providers {
		if got, ok := ParseProvider(p.String()); !ok || got != p {
			t.Errorf("ParseProvider(%q) round trip", p)
		}
		n += len(p.Rows())
	}
	if n != len(All()) {
		t.Errorf("provider rows cover %d of %d rows", n, len(All()))
	}
}

func TestDelistedRowsStillPrice(t *testing.T) {
	for _, m := range []string{"gpt-3.5-turbo", "o1", "claude-3-5-haiku-20241022"} {
		p := mustLookup(t, m)
		if p.Status != "retired" || !strings.Contains(p.Note, "no longer on the pricing page") {
			t.Errorf("%s: status %q note %q", m, p.Status, p.Note)
		}
	}
}

func TestAnthropicCacheExample(t *testing.T) {
	c, ok := mustLookup(t, "claude-sonnet-4-6").CostUsage(Usage{Input: 2_048, CacheRead: 45_000, CacheWrite5m: 3_500, Output: 1_024})
	if !ok || c.LongContext || !near(c.Input, 0.006_144) || !near(c.CacheRead, 0.013_5) ||
		!near(c.CacheWrite, 0.013_125) || !near(c.Output, 0.015_36) || !near(c.Total, 0.048_129) {
		t.Errorf("got %+v", c)
	}
}

func TestOpenAILongContextExample(t *testing.T) {
	p := mustLookup(t, "gpt-5.4")
	c, ok := p.CostUsage(Usage{Input: 100_000, CacheRead: 200_000, Output: 4_000})
	if !ok || !c.LongContext || !near(c.Input, 0.5) || !near(c.CacheRead, 0.1) || !near(c.Output, 0.09) || !near(c.Total, 0.69) {
		t.Errorf("got %+v", c)
	}
	if usd, ok := p.Cost(100_000, 4_000); !ok || !near(usd, 0.31) {
		t.Errorf("Cost = %v", usd)
	}
}

func TestSimpleAndLongContextCost(t *testing.T) {
	if usd, ok := Cost("claude-haiku-5-5", 10_000, 2_000); !ok || !near(usd, 0.002) {
		t.Errorf("Cost = %v %v", usd, ok)
	}
	h := mustLookup(t, "claude-haiku-5-5")
	if usd, _ := h.Cost(100_000, 0); !near(usd, 0.01) {
		t.Errorf("at threshold %v", usd)
	}
	if usd, _ := h.Cost(100_001, 0); !near(usd, 100_001*0.5/1e6) {
		t.Errorf("over threshold %v", usd)
	}
	if h.CacheWrite["1h"] != 0.2 {
		t.Errorf("1h cache write %v", h.CacheWrite["1h"])
	}
	at := Usage{Input: 60_000, CacheRead: 40_000}
	if c, _ := h.CostUsage(at); c.LongContext || math.Abs(c.Total-(60_000*0.1+40_000*0.01)/1e6) > 1e-15 {
		t.Errorf("at %+v", c)
	}
	at.CacheWrite1h = 1
	if c, _ := h.CostUsage(at); !c.LongContext || math.Abs(c.Input-60_000*0.5/1e6) > 1e-15 || math.Abs(c.CacheWrite-1.0/1e6) > 1e-15 {
		t.Errorf("over %+v", c)
	}
	g := mustLookup(t, "grok-4.7")
	if g.LongContext == nil || g.LongContext.ThresholdTokens != 199_999 {
		t.Fatal("grok-4.7 long context threshold")
	}
	if c, _ := g.CostUsage(Usage{Input: 200_000}); !c.LongContext {
		t.Error("grok-4.7 at 200k is long context")
	}
}

// The Rust crate's 1.0 cost, which Cost must equal bit for bit.
func cost10(p Price, in, out int64) (float64, bool) {
	i, o := p.Input, p.Output
	if l := p.LongContext; l != nil && in > l.ThresholdTokens {
		i, o = l.Input, l.Output
	}
	if i == nil || o == nil {
		return 0, false
	}
	return float64(float64(float64(in)**i)+float64(float64(out)**o)) / 1_000_000.0, true
}

func TestCostAgreesWithCostUsageAnd10(t *testing.T) {
	counts := []int64{0, 1, 999, 100_000, 100_001, 200_000, 200_001, 272_000, 272_001, 1_000_000, 12_345_678}
	for _, p := range All() {
		for _, i := range counts {
			for _, o := range counts {
				got, ok := p.Cost(i, o)
				want, wok := cost10(p, i, o)
				c, cok := p.CostUsage(Usage{Input: i, Output: o})
				if ok != wok || got != want || cok != ok || c.Total != got {
					t.Fatalf("%s %d %d: %v %v, 1.0 %v %v", p.Model, i, o, got, ok, want, wok)
				}
			}
		}
	}
}

func TestCacheBatchAndMissingPrices(t *testing.T) {
	pro := mustLookup(t, "gpt-5.5-pro")
	if c, _ := pro.CostUsage(Usage{CacheRead: 100_000}); c.CacheRead != 3.0 || c.Input != 0 {
		t.Errorf("cache read falls back to input: %+v", c)
	}
	if c, _ := pro.CostUsage(Usage{CacheRead: 1_000_000}); !c.LongContext || c.CacheRead != 60.0 {
		t.Errorf("long context cache read: %+v", c)
	}
	if _, ok := pro.CostUsage(Usage{Input: 272_001, Batch: true}); ok {
		t.Error("gpt-5.5-pro has no long-context batch price")
	}
	if _, ok := pro.CostUsage(Usage{Input: 272_000, Batch: true}); !ok {
		t.Error("gpt-5.5-pro batch at the threshold")
	}
	s := mustLookup(t, "claude-sonnet-4-6")
	u := Usage{CacheWrite5m: 1_000_000, CacheWrite1h: 1_000_000}
	if c, _ := s.CostUsage(u); c.CacheWrite != 3.75+6.0 {
		t.Errorf("cache writes %v", c.CacheWrite)
	}
	u.Batch = true
	if c, _ := s.CostUsage(u); c.CacheWrite != (3.75+6.0)/2.0 {
		t.Errorf("batch cache writes %v", c.CacheWrite)
	}
	haiku := mustLookup(t, "claude-haiku-4-5")
	b := Usage{Input: 10_000, CacheRead: 90_000, Output: 1_000, Batch: true}
	if c, _ := haiku.CostUsage(b); !near(c.Input, 0.005) || !near(c.CacheRead, 0.0045) || !near(c.Output, 0.0025) {
		t.Errorf("batch %+v", c)
	}
	if _, ok := mustLookup(t, "gpt-3.5-turbo").CostUsage(b); ok {
		t.Error("gpt-3.5-turbo has no batch price")
	}
	if _, ok := mustLookup(t, "gpt-6-sol").CostUsage(Usage{Input: 1, CacheWrite5m: 1}); ok {
		t.Error("gpt-6-sol has no 5m cache write price")
	}
	if _, ok := mustLookup(t, "text-embedding-3-small").CostUsage(Usage{}); ok {
		t.Error("embedding model priced")
	}
	if _, ok := s.CostUsage(Usage{Input: -1}); ok {
		t.Error("negative token count priced")
	}
}

func TestRowsAreCopies(t *testing.T) {
	p := mustLookup(t, "claude-sonnet-4-6")
	*p.Input = 999
	p.CacheWrite["5m"] = 999
	p.Aliases = append(p.Aliases, "x")
	q := mustLookup(t, "claude-sonnet-4-6")
	if f(q.Input) == 999 || q.CacheWrite["5m"] == 999 {
		t.Error("changing a returned row changed the table")
	}
}

// A host or platform path is priced at that host's own row, or not at all: never with the
// model maker's first-party row ("accounts/fireworks/models/deepseek-r1" is not DeepSeek's
// $0.30 / $1.20).
func TestHostPathsNeverTakeTheMakersPrice(t *testing.T) {
	for _, id := range []string{
		"accounts/fireworks/models/deepseek-r1",
		"accounts/fireworks/models/deepseek-chat",
		"fireworks_ai/accounts/fireworks/models/deepseek-r1",
		"fireworks_ai/deepseek-chat",
		"fireworks/gpt-4o",
		"together_ai/deepseek-chat",
		"together_ai/deepseek-ai/DeepSeek-R1",
		"together/claude-sonnet-4-6",
		"together_ai/openai/gpt-4o",
		"groq/gpt-4o",
		"groq/deepseek-chat",
		"bedrock/deepseek-r1",
		"bedrock/deepseek-chat",
		"bedrock/gpt-4o",
		"vertex_ai/deepseek-chat",
		"vertex_ai/gpt-4o",
		"azure/deepseek-r1",
		"azure/claude-sonnet-4-6",
		"openrouter/acme/not-a-model",
	} {
		if p, ok := Lookup(id); ok {
			t.Errorf("%s resolved to %s/%s", id, p.Provider, p.Model)
		}
		if _, ok := Cost(id, 1000, 1000); ok {
			t.Errorf("Cost(%s) priced it", id)
		}
	}
}

func TestHostPathsResolveToTheHostsOwnRow(t *testing.T) {
	for _, c := range []struct{ id, provider, model string }{
		{"accounts/fireworks/models/gpt-oss-120b", "fireworks", "accounts/fireworks/models/gpt-oss-120b"},
		{"fireworks_ai/accounts/fireworks/models/kimi-k3", "fireworks", "accounts/fireworks/models/kimi-k3"},
		{"fireworks_ai/deepseek-v4p1-flash", "fireworks", "accounts/fireworks/models/deepseek-v4p1-flash"},
		{"together_ai/openai/gpt-oss-120b", "together", "openai/gpt-oss-120b"},
		{"together_ai/moonshotai/Kimi-K3", "together", "moonshotai/Kimi-K3"},
		{"together/deepseek-ai/DeepSeek-V4.1-Flash", "together", "deepseek-ai/DeepSeek-V4.1-Flash"},
		{"groq/openai/gpt-oss-120b", "groq", "openai/gpt-oss-120b"},
		{"groq/qwen/qwen3.8-27b", "groq", "qwen/qwen3.8-27b"},
		// Bedrock's own rows (AWS price list): runtime id, US geo profile, mantle id.
		{"bedrock/us.deepseek.r1-v1:0", "bedrock", "deepseek.r1-v1:0"},
		{"bedrock/openai.gpt-oss-120b", "bedrock", "openai.gpt-oss-120b-1:0"},
		{"deepseek.r1-v1:0", "bedrock", "deepseek.r1-v1:0"},
		// OpenRouter's own rows, also under a host's name it lists models as.
		{"openrouter/deepseek/deepseek-r1-0528", "openrouter", "deepseek/deepseek-r1-0528"},
		{"openrouter/perplexity/sonar-pro", "openrouter", "perplexity/sonar-pro"},
		{"meta-llama/llama-3.3-70b-instruct", "openrouter", "meta-llama/llama-3.3-70b-instruct"},
		// Perplexity's Agent API rows.
		{"perplexity/sonar", "perplexity", "perplexity/sonar"},
		{"sonar", "perplexity", "perplexity/sonar"},
		{"perplexity/kimi-k3", "perplexity", "perplexity/kimi-k3"},
	} {
		p, ok := Lookup(c.id)
		if !ok || p.Provider != c.provider || p.Model != c.model {
			t.Errorf("%s: got %s/%s ok=%v", c.id, p.Provider, p.Model, ok)
		}
	}
}

func TestFirstPartyPrefixesStillResolve(t *testing.T) {
	for _, c := range []struct{ id, provider string }{
		{"anthropic/claude-sonnet-4-6", "anthropic"},
		{"openai/gpt-4o", "openai"},
		{"openai/gpt-4o-2024-11-20", "openai"},
		{"gemini/gemini-2.5-flash", "google"},
		{"models/gemini-2.5-flash", "google"},
		{"deepseek/deepseek-chat", "deepseek"},
		{"mistral/mistral-large-latest", "mistral"},
		{"xai/grok-4.7", "xai"},
		{"bedrock/us.anthropic.claude-sonnet-4-20250514-v1:0", "bedrock"},
		{"bedrock/us.anthropic.claude-sonnet-4-20250514-v2:0", "anthropic"},
		{"vertex_ai/gemini-2.5-pro", "google"},
		{"azure/gpt-4o", "openai"},
		{"openrouter/anthropic/claude-sonnet-4-6", "anthropic"},
	} {
		if p, ok := Lookup(c.id); !ok || p.Provider != c.provider {
			t.Errorf("%s: got %q ok=%v", c.id, p.Provider, ok)
		}
	}
	for _, id := range []string{"anthropic/gpt-4o", "openai/claude-sonnet-4-6", "openai/deepseek-chat", "huggingface/deepseek-r1", "deepseek-ai/DeepSeek-R1", "accounts/fireworks/models/not-a-model"} {
		if p, ok := Lookup(id); ok {
			t.Errorf("%s resolved to %s/%s", id, p.Provider, p.Model)
		}
	}
}

func TestLookupProviderDoesNotCrossHosts(t *testing.T) {
	for _, c := range [][2]string{
		{"deepseek", "accounts/fireworks/models/deepseek-chat"},
		{"deepseek", "together_ai/deepseek-chat"},
		{"groq", "fireworks_ai/accounts/fireworks/models/gpt-oss-120b"},
		{"openrouter", "groq/openai/gpt-oss-120b"},
	} {
		if p, ok := LookupProvider(c[0], c[1]); ok {
			t.Errorf("%s %s resolved to %s/%s", c[0], c[1], p.Provider, p.Model)
		}
	}
	if p, ok := LookupProvider("openai", "azure/gpt-4.1"); !ok || p.Provider != "openai" {
		t.Errorf("azure/gpt-4.1 under openai: %q %v", p.Provider, ok)
	}
}

func TestPlatformRowsOnlyAnswerTheirExactID(t *testing.T) {
	// gpt-4 is a retired OpenAI id; OpenRouter lists openai/gpt-4, but a bare id only matches
	// a platform row by its exact id.
	if p, ok := Lookup("gpt-4"); ok && p.Provider != "openai" {
		t.Errorf("gpt-4 resolved to %s/%s", p.Provider, p.Model)
	}
	if p, ok := Lookup("openai/gpt-oss-120b"); !ok || p.Provider != "groq" {
		t.Errorf("openai/gpt-oss-120b resolved to %s/%s", p.Provider, p.Model)
	}
	p, ok := Lookup("bedrock/us.deepseek.r1-v1:0")
	if !ok || f(p.Input) != 1.35 || f(p.Output) != 5.4 {
		t.Errorf("bedrock DeepSeek-R1: %v %v", p.Input, p.Output)
	}
}

func TestBedrockClaudeRegionalAndGlobalPrices(t *testing.T) {
	// AWS price list: regional endpoints (in-Region id, geographic profiles) are 10% above the
	// global profile for Claude Sonnet 4.5 and later; the global profile is Anthropic's list price.
	regional := mustLookup(t, "us.anthropic.claude-sonnet-4-5-20250929-v1:0")
	if regional.Provider != "bedrock" || f(regional.Input) != 3.3 || f(regional.Output) != 16.5 || f(regional.CacheRead) != 0.33 {
		t.Errorf("regional row %s/%s %v/%v", regional.Provider, regional.Model, f(regional.Input), f(regional.Output))
	}
	for _, profile := range []string{"eu.", "jp.", "au.", ""} {
		if got := mustLookup(t, profile+"anthropic.claude-sonnet-4-5-20250929-v1:0"); !same(got, regional) {
			t.Errorf("%s profile = %s", profile, got.Model)
		}
	}
	global := mustLookup(t, "global.anthropic.claude-sonnet-4-5-20250929-v1:0")
	maker, _ := LookupProvider("anthropic", "claude-sonnet-4-5")
	if global.Provider != "bedrock" || f(global.Input) != f(maker.Input) || f(global.Output) != f(maker.Output) {
		t.Errorf("global row %s %v/%v vs %v/%v", global.Provider, f(global.Input), f(global.Output), f(maker.Input), f(maker.Output))
	}
}

func TestBedrockClaudeRowsOnlyMatchExactIDs(t *testing.T) {
	for _, c := range [][3]string{
		{"", "apac.anthropic.claude-sonnet-4-5-20250929-v1:0", "anthropic"},
		{"bedrock", "claude-sonnet-4-6", "anthropic"},
		{"", "bedrock/claude-sonnet-4-6", "anthropic"},
		{"anthropic", "us.anthropic.claude-sonnet-4-6", "anthropic"},
		{"", "US.ANTHROPIC.CLAUDE-SONNET-4-6", "bedrock"},
		{"bedrock", "bedrock/us.anthropic.claude-sonnet-4-6", "bedrock"},
		{"", "jp.anthropic.claude-opus-4-1-20250805-v1:0", "anthropic"},
		{"", "jp.anthropic.claude-sonnet-4-5-20250929-v1:0", "bedrock"},
		{"", "ca.anthropic.claude-opus-4-1-20250805-v1:0", "anthropic"},
	} {
		var p Price
		var ok bool
		if c[0] == "" {
			p, ok = Lookup(c[1])
		} else {
			p, ok = LookupProvider(c[0], c[1])
		}
		if !ok || p.Provider != c[2] {
			t.Errorf("%q %q: %s/%s, want %s", c[0], c[1], p.Provider, p.Model, c[2])
		}
	}
}

func TestOpenAICacheWrites30m12h(t *testing.T) {
	p, ok := Lookup("gpt-6.2-sol")
	if !ok {
		t.Fatal("gpt-6.2-sol missing")
	}
	c, ok := p.CostUsage(Usage{Input: 1000, CacheWrite12h: 20000, Output: 1000})
	if !ok || math.Abs(c.Total-0.112) > 1e-12 {
		t.Fatalf("12h: %v %v", c, ok)
	}
	c, ok = p.CostUsage(Usage{Input: 260000, CacheWrite30m: 20000, Output: 1000})
	if !ok || !c.LongContext {
		t.Fatalf("30m long context: %v %v", c, ok)
	}
	o, _ := Lookup("claude-opus-5-5")
	if _, ok := o.CostUsage(Usage{Input: 1, CacheWrite12h: 1}); ok {
		t.Fatal("opus has no 12h price")
	}
}
