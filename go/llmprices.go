// Package llmprices holds dated, source-cited LLM API prices (Anthropic, OpenAI, Google
// Gemini, DeepSeek, Mistral, xAI, Cohere, Groq, Together AI and Fireworks AI) in USD per 1M
// tokens, with model-id lookup and per-request costs.
//
// The table is prices.json from https://github.com/Mattbusel/llm-prices, embedded at build
// time: no network access, no dependencies. Every row carries the provider's pricing page
// (SourceURL) and the date it was read (Checked). It is the same table, with the same lookup
// rules, as the Rust crate, the Python package and the JavaScript module.
//
//	p, ok := llmprices.LookupProvider("google_genai", "gemini-2.5-flash")
//	// p.Input = 0.3, p.Output = 2.5 (USD per 1M tokens)
//	usd, ok := llmprices.Cost("claude-sonnet-4-6", 12_000, 800)
//
// Lookup accepts aliases, any ASCII case, dated snapshots ("gpt-4o-2024-08-06" finds
// "gpt-4o" unless the snapshot has its own row), "-latest" ids, Bedrock ids
// ("us.anthropic.claude-sonnet-4-20250514-v1:0"), Vertex "@date" ids and provider prefixes
// ("models/", "openai/", "together_ai/", ...). When the caller knows which provider served a
// request, LookupProvider only searches the rows that provider sells.
//
// A false ok means the table has no price: keep your own fallback, never treat it as zero.
package llmprices

import (
	"bytes"
	"crypto/sha256"
	_ "embed"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"math"
	"strconv"
	"strings"
)

//go:embed prices.json
var pricesJSON []byte

// Generated is the date the table was generated (ISO 8601).
var Generated string

// PricesVersion is the version of the embedded table: "sha256:" and the SHA-256 of its
// prices.json (UTF-8, LF line endings) in lowercase hex. Every release states it in its notes,
// and the Rust, Python and JavaScript packages carry the same value as PRICES_VERSION. Record
// it as gen_ai.usage.cost.pricing.version next to costs computed from this table.
var PricesVersion string

// LongContext holds the prices that apply when a request is over a provider's long-context
// threshold. Nil fields mean the page lists no price.
type LongContext struct {
	// Requests whose prompt is over this many tokens pay these prices. The prompt counts
	// uncached input, cache reads and cache writes together.
	ThresholdTokens int64
	// Uncached input price above the threshold, USD per 1M tokens.
	Input *float64
	// Output price above the threshold (reasoning tokens included), USD per 1M tokens.
	Output *float64
	// Price of input tokens served from the prompt cache above the threshold.
	CacheRead *float64
	// Cache write price per cache lifetime, for example {"5m": 0.625}.
	CacheWrite map[string]float64
	// Batch API input price above the threshold, USD per 1M tokens.
	BatchInput *float64
	// Batch API output price above the threshold, USD per 1M tokens.
	BatchOutput *float64
}

// Price is one model's prices in USD per 1M tokens. A nil price field means the provider's
// page lists no price for it.
type Price struct {
	// Provider is the company that sells the model at these prices: "anthropic", "openai",
	// "google", "deepseek", "mistral", "xai", "cohere", "groq", "together" or "fireworks".
	Provider string
	// Model is the API model id.
	Model string
	// Name is the model's display name on the pricing page ("" when it has none).
	Name string
	// Aliases are other ids the provider documents for the same model.
	Aliases []string
	// Status is "listed", "retired" (still sold on some cloud platforms) or "limited".
	Status string
	// Input is the uncached input price, USD per 1M tokens.
	Input *float64
	// Output is the output price, USD per 1M tokens. Reasoning tokens bill at this price.
	// Nil for embedding models.
	Output *float64
	// CacheRead is the price of input tokens served from the prompt cache.
	CacheRead *float64
	// CacheWrite is the cache write price per cache lifetime, for example
	// {"5m": 3.75, "1h": 6}. Empty when the provider does not charge for cache writes.
	CacheWrite map[string]float64
	// BatchInput is the Batch API input price, USD per 1M tokens.
	BatchInput *float64
	// BatchOutput is the Batch API output price, USD per 1M tokens.
	BatchOutput *float64
	// LongContext holds prices for requests over a long-context threshold, or nil.
	LongContext *LongContext
	// Tiers holds the prices of other service tiers ("flex", "priority", "fast", ...) by
	// name; see Price.Tier. Empty when the page lists none. A tier's own Tiers is empty.
	Tiers map[string]Price
	// SourceURL is the provider's official pricing page this row was read from.
	SourceURL string
	// Checked is the ISO date the row was checked against SourceURL.
	Checked string
	// Note holds notes from the table (tiers, conditions, why a price is missing).
	Note string
}

// Usage holds the token counts of one API response, the input to Price.CostUsage. Fields you
// do not set stay zero.
//
// From provider responses: Input is Anthropic's input_tokens, OpenAI's prompt_tokens minus
// cached_tokens, or Gemini's promptTokenCount minus cachedContentTokenCount. CacheRead is
// cache_read_input_tokens, prompt_tokens_details.cached_tokens or cachedContentTokenCount.
// CacheWrite5m and CacheWrite1h are Anthropic's cache_creation.ephemeral_5m_input_tokens and
// ephemeral_1h_input_tokens (a bare cache_creation_input_tokens is the 5-minute lifetime).
// CacheWrite30m and CacheWrite12h are tokens written with OpenAI's 30-minute and 12-hour
// retention, on the OpenAI rows that list those cache-write prices.
// Output is output_tokens, completion_tokens, or candidatesTokenCount plus
// thoughtsTokenCount.
type Usage struct {
	// Uncached input tokens. Do not include tokens counted in CacheRead or the cache writes.
	Input int64
	// Output tokens, reasoning or thinking tokens included.
	Output int64
	// Input tokens served from the prompt cache.
	CacheRead int64
	// Input tokens written to the cache with a 5-minute lifetime.
	CacheWrite5m int64
	// Input tokens written to the cache with a 1-hour lifetime.
	CacheWrite1h int64
	// The request went through the provider's Batch API.
	Batch bool
	// Input tokens written to the cache with a 30-minute lifetime (OpenAI rows).
	CacheWrite30m int64
	// Input tokens written to the cache with a 12-hour lifetime (OpenAI rows).
	CacheWrite12h int64
}

// PromptTokens is uncached input plus cache reads plus cache writes: the number compared
// against a model's long-context threshold.
func (u Usage) PromptTokens() int64 {
	return u.Input + u.CacheRead + u.CacheWrite5m + u.CacheWrite1h + u.CacheWrite30m + u.CacheWrite12h
}

// CostBreakdown is the cost in USD of one response, split by token kind.
type CostBreakdown struct {
	Input      float64 // uncached input tokens
	Output     float64 // output tokens
	CacheRead  float64 // input tokens served from the prompt cache
	CacheWrite float64 // cache writes, all lifetimes together
	Total      float64 // sum of the other fields
	// LongContext is true when the prompt was over the model's long-context threshold, so
	// long-context prices applied.
	LongContext bool
}

const perM = 1_000_000.0

// Tier returns the prices of one service tier as a Price (same provider and model), or p
// itself for "" and "standard". ok is false when the page lists no such tier for the model.
//
// Tier prices follow the same cost rules as the row: a tier that lists no cache-read price
// bills cache reads as its input, and tiers have no batch prices (the Python package's
// Price.tier rule).
func (p Price) Tier(name string) (Price, bool) {
	if name == "" || name == "standard" {
		return p, true
	}
	t, ok := p.Tiers[name]
	if !ok {
		return Price{}, false
	}
	return t.clone(), true
}

// InputPerToken is Input in USD per token. ok is false when the page lists no price.
func (p Price) InputPerToken() (usd float64, ok bool) {
	if p.Input == nil {
		return 0, false
	}
	return *p.Input / perM, true
}

// OutputPerToken is Output in USD per token. ok is false when the page lists no price
// (embedding models).
func (p Price) OutputPerToken() (usd float64, ok bool) {
	if p.Output == nil {
		return 0, false
	}
	return *p.Output / perM, true
}

// Cost is the standard (non-batch, uncached) cost in USD of one request. It uses the
// long-context prices when inputTokens is over the model's threshold. ok is false when a
// needed price is not listed or a token count is negative.
//
// When the response reports cached tokens use CostUsage: cached tokens count toward the
// long-context threshold and bill at their own price.
func (p Price) Cost(inputTokens, outputTokens int64) (usd float64, ok bool) {
	c, ok := p.CostUsage(Usage{Input: inputTokens, Output: outputTokens})
	return c.Total, ok
}

// CostUsage is the cost in USD of one response from its token counts, split by token kind.
//
// Rules (the same as the Rust crate's Price::cost_usage):
//   - Long context: when the model has a LongContext tier and u.PromptTokens() is strictly
//     greater than its threshold, every token bills at the long-context prices.
//   - Batch: when u.Batch is set, input and output bill at the batch prices; cache reads and
//     writes get the same discount as input (batch input price over standard input price).
//   - Cache reads bill at the cache-read price, or as ordinary input when none is listed.
//   - Cache writes bill at CacheWrite["5m"], CacheWrite["1h"], CacheWrite["30m"] and
//     CacheWrite["12h"].
//
// ok is false when a price it needs is not listed (input or output, batch prices for a batch
// request, long-context prices above the threshold, the cache-write price for a lifetime
// with a non-zero token count) or when a token count is negative.
func (p Price) CostUsage(u Usage) (c CostBreakdown, ok bool) {
	if u.Input < 0 || u.Output < 0 || u.CacheRead < 0 || u.CacheWrite5m < 0 || u.CacheWrite1h < 0 || u.CacheWrite30m < 0 || u.CacheWrite12h < 0 {
		return CostBreakdown{}, false
	}
	t := tier{p.Input, p.Output, p.CacheRead, p.CacheWrite, p.BatchInput, p.BatchOutput}
	lc := false
	if l := p.LongContext; l != nil && u.PromptTokens() > l.ThresholdTokens {
		t = tier{l.Input, l.Output, l.CacheRead, l.CacheWrite, l.BatchInput, l.BatchOutput}
		lc = true
	}
	if t.input == nil {
		return CostBreakdown{}, false
	}
	standardInput := *t.input
	var inRate, outRate, discount float64
	if u.Batch {
		if t.batchInput == nil || t.batchOutput == nil {
			return CostBreakdown{}, false
		}
		inRate, outRate = *t.batchInput, *t.batchOutput
		discount = 1.0
		if standardInput > 0 {
			discount = inRate / standardInput
		}
	} else {
		if t.output == nil {
			return CostBreakdown{}, false
		}
		inRate, outRate, discount = standardInput, *t.output, 1.0
	}
	readRate := inRate
	if t.cacheRead != nil {
		readRate = float64(*t.cacheRead * discount)
	}
	write := func(ttl string, tokens int64) (float64, bool) {
		if tokens == 0 {
			return 0, true
		}
		rate, ok := t.cacheWrite[ttl]
		if !ok {
			return 0, false
		}
		return float64(float64(float64(tokens)*rate) * discount), true
	}
	w5, ok5 := write("5m", u.CacheWrite5m)
	w1, ok1 := write("1h", u.CacheWrite1h)
	w30, ok30 := write("30m", u.CacheWrite30m)
	w12, ok12 := write("12h", u.CacheWrite12h)
	if !ok5 || !ok1 || !ok30 || !ok12 {
		return CostBreakdown{}, false
	}
	// Each product is tokens x USD-per-1M; the total adds the products before dividing once,
	// in the same order as the Rust crate and the Python package. The float64 conversions
	// keep the compiler from fusing a multiply and an add, so results are bit-for-bit equal
	// to theirs on every architecture.
	pInput := float64(float64(u.Input) * inRate)
	pRead := float64(float64(u.CacheRead) * readRate)
	pWrite := float64(float64(float64(w5+w1)+w30) + w12)
	pOutput := float64(float64(u.Output) * outRate)
	return CostBreakdown{
		Input:       pInput / perM,
		Output:      pOutput / perM,
		CacheRead:   pRead / perM,
		CacheWrite:  pWrite / perM,
		Total:       float64(float64(float64(pInput+pRead)+pWrite)+pOutput) / perM,
		LongContext: lc,
	}, true
}

type tier struct {
	input, output, cacheRead *float64
	cacheWrite               map[string]float64
	batchInput, batchOutput  *float64
}

// All returns every row of the table, in prices.json order: Anthropic, OpenAI, Google and
// DeepSeek first, then Mistral, xAI, Cohere, Groq, Together AI and Fireworks AI. The slice
// and its rows are copies; changing them does not change the table.
func All() []Price {
	return defaultTable.All()
}

// Lookup finds a model by id across every provider in the table. See the package doc for
// the id forms it accepts. When the id starts with a provider name and a slash ("groq/",
// "together_ai/", ...), that provider is tried first. A host or platform path ("groq/",
// "together_ai/", "fireworks_ai/", "accounts/fireworks/models/", "bedrock/", "vertex_ai/",
// "azure/", "openrouter/") is only priced at that host, or at the model maker's list price
// where the platform charges it (FallbackProviders); otherwise ok is false, never another
// provider's row, so "accounts/fireworks/models/deepseek-r1" does not get DeepSeek's own
// price. A model maker's prefix ("anthropic/", "openai/", ...) on a model that maker does not
// sell only matches rows whose own id carries the same prefix (Groq's "openai/gpt-oss-120b").
// Without a provider prefix the first matching row in table order wins, model makers before
// the hosts that resell open-weight models. Use LookupProvider whenever you know which
// provider served the request.
func Lookup(model string) (Price, bool) {
	return defaultTable.Lookup(model)
}

// LookupProvider finds model as sold by provider. provider is any name ParseProvider
// accepts ("openai", "google_genai", "vertex_ai", "bedrock_converse", "azure_openai",
// "together_ai", ...). Only rows that provider sells are searched; Vertex AI, Bedrock, Azure
// and OpenRouter, which have no rows of their own, fall back to the list price of the model
// makers they resell, and the returned row's Provider says whose price it is. ok is false
// when the provider name is unknown ("ollama") or the table has no price for the model there.
func LookupProvider(provider, model string) (Price, bool) {
	pv, ok := ParseProvider(provider)
	if !ok {
		return Price{}, false
	}
	return pv.Lookup(model)
}

// Cost is the standard (non-batch, uncached) cost in USD of one request to model, found
// with Lookup. ok is false when the model is not in the table or a needed price is not
// listed.
func Cost(model string, inputTokens, outputTokens int64) (usd float64, ok bool) {
	p, ok := Lookup(model)
	if !ok {
		return 0, false
	}
	return p.Cost(inputTokens, outputTokens)
}

// CostProvider is Cost for a model found with LookupProvider.
func CostProvider(provider, model string, inputTokens, outputTokens int64) (usd float64, ok bool) {
	p, ok := LookupProvider(provider, model)
	if !ok {
		return 0, false
	}
	return p.Cost(inputTokens, outputTokens)
}

func (p Price) clone() Price {
	q := p
	q.Aliases = append([]string(nil), p.Aliases...)
	q.Input, q.Output, q.CacheRead = clonef(p.Input), clonef(p.Output), clonef(p.CacheRead)
	q.BatchInput, q.BatchOutput = clonef(p.BatchInput), clonef(p.BatchOutput)
	q.CacheWrite = clonem(p.CacheWrite)
	if p.Tiers != nil {
		q.Tiers = make(map[string]Price, len(p.Tiers))
		for k, t := range p.Tiers {
			q.Tiers[k] = t.clone()
		}
	}
	if p.LongContext != nil {
		l := *p.LongContext
		l.Input, l.Output, l.CacheRead = clonef(l.Input), clonef(l.Output), clonef(l.CacheRead)
		l.BatchInput, l.BatchOutput = clonef(l.BatchInput), clonef(l.BatchOutput)
		l.CacheWrite = clonem(l.CacheWrite)
		q.LongContext = &l
	}
	return q
}

func clonef(v *float64) *float64 {
	if v == nil {
		return nil
	}
	x := *v
	return &x
}

func clonem(m map[string]float64) map[string]float64 {
	out := make(map[string]float64, len(m))
	for k, v := range m {
		out[k] = v
	}
	return out
}

// -- loading prices.json ----------------------------------------------------------------------

type rawTier struct {
	Input       *json.Number           `json:"input"`
	Output      *json.Number           `json:"output"`
	CacheRead   *json.Number           `json:"cache_read"`
	CacheWrite  map[string]json.Number `json:"cache_write"`
	BatchInput  *json.Number           `json:"batch_input"`
	BatchOutput *json.Number           `json:"batch_output"`
}

type rawLongContext struct {
	rawTier
	ThresholdTokens int64 `json:"threshold_tokens"`
}

type rawRow struct {
	rawTier
	Provider    string          `json:"provider"`
	Model       string          `json:"model"`
	Name        *string         `json:"name"`
	Aliases     []string        `json:"aliases"`
	Status      string          `json:"status"`
	SourceURL   string          `json:"source_url"`
	Checked     string          `json:"checked"`
	Note        *string         `json:"note"`
	LongContext *rawLongContext `json:"long_context"`
	OtherTiers  map[string]struct {
		rawTier
		LongContext *rawLongContext `json:"long_context"`
	} `json:"other_tiers"`
}

var defaultTable = mustLoad(pricesJSON)

func mustLoad(b []byte) *Table {
	t, err := ParseTable(b)
	if err != nil {
		panic("llmprices: embedded " + err.Error())
	}
	Generated = t.generated
	PricesVersion = t.version
	return t
}

// Table is a price table read from a prices.json document. The package-level functions use
// the table embedded at build time (Default); ParseTable reads another copy, for example a
// newer prices.json downloaded from a release, with the same lookup and cost rules. A Table
// is never changed after ParseTable returns, so it is safe for concurrent use.
type Table struct {
	rows      []Price
	generated string
	version   string
}

// Default returns the table embedded at build time.
func Default() *Table { return defaultTable }

// ParseTable reads a prices.json document (the schema at
// https://github.com/Mattbusel/llm-prices#schema). It returns an error when the document is
// not valid JSON, has no rows, has a row without a provider or model, or holds a price that is
// not a finite non-negative number.
func ParseTable(b []byte) (t *Table, err error) {
	defer func() {
		if r := recover(); r != nil {
			t, err = nil, fmt.Errorf("prices.json: %v", r)
		}
	}()
	var doc struct {
		Generated string   `json:"generated"`
		Models    []rawRow `json:"models"`
	}
	if err := json.Unmarshal(b, &doc); err != nil {
		return nil, fmt.Errorf("prices.json: %w", err)
	}
	if len(doc.Models) == 0 {
		return nil, errors.New("prices.json: no models")
	}
	rows := make([]Price, 0, len(doc.Models))
	for _, r := range doc.Models {
		if r.Provider == "" || !cleanID(r.Model) {
			return nil, fmt.Errorf("prices.json: row %q/%q has no provider or no usable model id", r.Provider, r.Model)
		}
		for _, a := range r.Aliases {
			if !cleanID(a) {
				return nil, fmt.Errorf("prices.json: %s/%s has an empty or space-padded alias %q", r.Provider, r.Model, a)
			}
		}
		p := Price{
			Provider:  r.Provider,
			Model:     r.Model,
			Aliases:   r.Aliases,
			Status:    r.Status,
			SourceURL: r.SourceURL,
			Checked:   r.Checked,
		}
		if p.Aliases == nil {
			p.Aliases = []string{}
		}
		if r.Name != nil {
			p.Name = *r.Name
		}
		if r.Note != nil {
			p.Note = *r.Note
		}
		where := r.Provider + "/" + r.Model
		p.Input, p.Output, p.CacheRead = num(r.Input, where), num(r.Output, where), num(r.CacheRead, where)
		p.CacheWrite = nums(r.CacheWrite, where)
		p.BatchInput, p.BatchOutput = num(r.BatchInput, where), num(r.BatchOutput, where)
		p.LongContext = longContext(r.LongContext, where, true)
		p.Tiers = make(map[string]Price, len(r.OtherTiers))
		for name, t := range r.OtherTiers {
			q := Price{
				Provider:  p.Provider,
				Model:     p.Model,
				Name:      p.Name,
				Aliases:   append([]string{}, p.Aliases...),
				Status:    p.Status,
				SourceURL: p.SourceURL,
				Checked:   p.Checked,
				Note:      name + " tier",
				Input:     num(t.Input, where),
				Output:    num(t.Output, where),
				CacheRead: num(t.CacheRead, where),
				Tiers:     map[string]Price{},
			}
			q.CacheWrite = nums(t.CacheWrite, where)
			// Tiers have no batch prices (the Python package's rule).
			q.LongContext = longContext(t.LongContext, where, false)
			p.Tiers[name] = q
		}
		rows = append(rows, p)
	}
	return &Table{rows: rows, generated: doc.Generated, version: Version(b)}, nil
}

// cleanID reports whether id is a usable model id: not empty and not padded with spaces
// (lookups trim the id they are given, so a padded row id could never match).
func cleanID(id string) bool {
	return id != "" && strings.TrimSpace(id) == id
}

func longContext(l *rawLongContext, where string, batch bool) *LongContext {
	if l == nil {
		return nil
	}
	out := &LongContext{
		ThresholdTokens: l.ThresholdTokens,
		Input:           num(l.Input, where),
		Output:          num(l.Output, where),
		CacheRead:       num(l.CacheRead, where),
		CacheWrite:      nums(l.CacheWrite, where),
	}
	if batch {
		out.BatchInput, out.BatchOutput = num(l.BatchInput, where), num(l.BatchOutput, where)
	}
	return out
}

// Version returns the prices version of a prices.json document: "sha256:" and the SHA-256 of
// its bytes with CRLF line endings turned into LF, in lowercase hex. It is the function that
// produces PricesVersion and the PRICES_VERSION constant of the other packages.
func Version(prices []byte) string {
	sum := sha256.Sum256(bytes.ReplaceAll(prices, []byte("\r\n"), []byte("\n")))
	return "sha256:" + hex.EncodeToString(sum[:])
}

// Generated is the date the table was generated (ISO 8601).
func (t *Table) Generated() string { return t.generated }

// Version is the table's prices version (see the package-level Version).
func (t *Table) Version() string { return t.version }

// Len is the number of rows.
func (t *Table) Len() int { return len(t.rows) }

// All returns every row in table order (copies).
func (t *Table) All() []Price {
	out := make([]Price, len(t.rows))
	for i := range t.rows {
		out[i] = t.rows[i].clone()
	}
	return out
}

// Rows returns the rows provider sells, in table order (copies). See Provider.Rows.
func (t *Table) Rows(provider Provider) []Price {
	var out []Price
	for i := range t.rows {
		if t.rows[i].Provider == string(provider) {
			out = append(out, t.rows[i].clone())
		}
	}
	return out
}

// Lookup is the package-level Lookup on this table.
func (t *Table) Lookup(model string) (Price, bool) {
	i := lookupIndex(t.rows, model)
	if i < 0 {
		return Price{}, false
	}
	return t.rows[i].clone(), true
}

// LookupIn is Provider.Lookup on this table.
func (t *Table) LookupIn(provider Provider, model string) (Price, bool) {
	i := provider.lookupIndex(t.rows, model)
	if i < 0 {
		return Price{}, false
	}
	return t.rows[i].clone(), true
}

// LookupProvider is the package-level LookupProvider on this table.
func (t *Table) LookupProvider(provider, model string) (Price, bool) {
	pv, ok := ParseProvider(provider)
	if !ok {
		return Price{}, false
	}
	return t.LookupIn(pv, model)
}

// num parses a price as written in prices.json. strconv.ParseFloat rounds correctly, so the
// float is the one Rust, Python and JavaScript read from the same text.
func num(n *json.Number, where string) *float64 {
	if n == nil {
		return nil
	}
	v, err := strconv.ParseFloat(n.String(), 64)
	if err != nil || v < 0 || math.IsInf(v, 0) || math.IsNaN(v) {
		panic(fmt.Sprintf("%s: price %q is not a finite non-negative number", where, n.String()))
	}
	return &v
}

func nums(m map[string]json.Number, where string) map[string]float64 {
	out := make(map[string]float64, len(m))
	for k, n := range m {
		out[k] = *num(&n, where)
	}
	return out
}
