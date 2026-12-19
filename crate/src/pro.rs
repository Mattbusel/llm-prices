//! Client for llm-prices Pro, the hosted live version of this table (feature `pro`).
//!
//! The bundled table is a snapshot taken when this crate version was published. Pro is the
//! live service at <https://prices.tensorust.com>: the table re-read from the providers every
//! hour, every field-level price change since tracking began behind a cursor, per-model price
//! history, alerts pushed to your webhook, and a cost optimizer that prices your real usage
//! export and finds the cheapest model mix that meets your constraints.
//!
//! Keys come from <https://prices.tensorust.com/#pricing>. Every call returns
//! [`ProError::Unauthorized`] without a valid key and [`ProError::PaymentRequired`] when the
//! subscription is not active.
//!
//! ```no_run
//! # fn main() -> Result<(), llm_prices::pro::ProError> {
//! use llm_prices::pro::Pro;
//!
//! let pro = Pro::from_env()?; // LLM_PRICES_KEY
//! // Every price change after the cursor you stored last time.
//! let page = pro.changes(0)?;
//! for c in &page.events {
//!     println!("{} {}/{} {:?}: {} -> {}", c.at, c.provider, c.model, c.field, c.old, c.new);
//! }
//! // Your bill and the cheapest mix, from an OpenAI or Anthropic usage export or a CSV.
//! let csv = "date,model,input_tokens,output_tokens\n2026-12-01,gpt-5.5,900000000,40000000\n";
//! let plan = pro.optimize_csv(csv)?;
//! println!("save ${}/month", plan["saved_monthly_usd"]);
//! # Ok(()) }
//! ```

use std::fmt;
use std::time::Duration;

use serde::{Deserialize, Serialize};
use serde_json::Value;

/// The service's base URL.
pub const DEFAULT_BASE_URL: &str = "https://prices.tensorust.com";

/// Where to get a key.
pub const PRICING_URL: &str =
    "https://prices.tensorust.com/checkout?plan=pro&channel=crate&context=price-freshness";

/// Errors from the Pro API.
#[derive(Debug)]
pub enum ProError {
    /// 401: no key, or a key the service does not know.
    Unauthorized(String),
    /// 402: the key's subscription is not active.
    PaymentRequired(String),
    /// Any other HTTP status, with the service's error message.
    Http(u16, String),
    /// The request did not complete (DNS, TLS, timeout).
    Transport(String),
    /// The response was not the JSON this client expects.
    Decode(String),
    /// `LLM_PRICES_KEY` is not set.
    MissingKey,
}

impl fmt::Display for ProError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            ProError::Unauthorized(m) => write!(f, "llm-prices Pro: unauthorized: {m}"),
            ProError::PaymentRequired(m) => write!(f, "llm-prices Pro: payment required: {m}"),
            ProError::Http(s, m) => write!(f, "llm-prices Pro: HTTP {s}: {m}"),
            ProError::Transport(m) => write!(f, "llm-prices Pro: request failed: {m}"),
            ProError::Decode(m) => write!(f, "llm-prices Pro: bad response: {m}"),
            ProError::MissingKey => write!(
                f,
                "llm-prices Pro: set LLM_PRICES_KEY to refresh prices while your app runs, without rebuilding for every price change. Pro ($39/month): {PRICING_URL}"
            ),
        }
    }
}

impl std::error::Error for ProError {}

/// One field-level price change from the change log.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Change {
    /// Position in the log; pass the largest one you have seen as the next cursor.
    pub seq: u64,
    /// When the change was recorded (RFC 3339).
    pub at: String,
    /// Provider id, as in [`crate::Price::provider`].
    pub provider: String,
    /// Model id, as in [`crate::Price::model`].
    pub model: String,
    /// `added`, `removed` or `changed`.
    pub kind: String,
    /// For `changed`: `input`, `output`, `cache_read`, `cache_write`, `batch_input`,
    /// `batch_output`, `long_context`, `other_tiers` or `status`.
    #[serde(default)]
    pub field: Option<String>,
    /// Previous value (USD per 1M tokens for prices).
    #[serde(default)]
    pub old: Value,
    /// New value.
    #[serde(default)]
    pub new: Value,
    /// Percent change for numeric fields.
    #[serde(default)]
    pub change_pct: Option<f64>,
}

/// A page of the change log.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ChangesPage {
    /// The cursor this page was read after.
    pub cursor: u64,
    /// The cursor for the next call.
    pub next_cursor: u64,
    /// The newest sequence number in the log.
    pub head: u64,
    /// More events after `next_cursor`.
    pub has_more: bool,
    /// The changes, oldest first.
    pub events: Vec<Change>,
}

/// A current, owned model rate for local routing. Rates are USD per million
/// tokens; a missing rate remains missing.
#[derive(Debug, Clone, Deserialize)]
pub struct LiveRate {
    /// Exact provider ID.
    pub provider: String,
    /// Exact model ID.
    pub model: String,
    /// Date the provider rate was checked, when reported.
    #[serde(default)]
    pub checked: Option<String>,
    /// Published listing status, when reported.
    #[serde(default)]
    pub status: Option<String>,
    /// Standard input rate per million tokens.
    pub input: Option<f64>,
    /// Standard output rate per million tokens.
    pub output: Option<f64>,
}

impl LiveRate {
    /// Cost of ordinary uncached input and output tokens. Missing, negative or
    /// non-finite rates return None; this method does not price cache or other tiers.
    pub fn cost(&self, input_tokens: u64, output_tokens: u64) -> Option<f64> {
        let input = self.input.filter(|v| v.is_finite() && *v >= 0.0)?;
        let output = self.output.filter(|v| v.is_finite() && *v >= 0.0)?;
        let total = (input * input_tokens as f64 + output * output_tokens as f64) / 1_000_000.0;
        total.is_finite().then_some(total)
    }
}

/// Snapshot fetched once per application refresh, then queried locally without
/// a network request for every model decision.
#[derive(Debug, Clone, Deserialize)]
pub struct LiveCatalog {
    /// When the server generated the snapshot.
    pub prices_as_of: String,
    /// Model rows from the hourly-refreshed table.
    pub models: Vec<LiveRate>,
}

impl LiveCatalog {
    /// Exact provider/model lookup. Refresh the catalog when prices are too old
    /// for your application. Missing rows are never guessed from another provider.
    pub fn lookup(&self, provider: &str, model: &str) -> Option<&LiveRate> {
        self.models.iter().find(|r| {
            r.provider == provider && r.model == model && r.status.as_deref() != Some("retired")
        })
    }
}

/// A client for the Pro API. Cheap to clone; reuses connections.
#[derive(Clone)]
pub struct Pro {
    key: String,
    base: String,
    agent: ureq::Agent,
}

impl fmt::Debug for Pro {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("Pro")
            .field("base", &self.base)
            .finish_non_exhaustive()
    }
}

impl Pro {
    /// A client with an API key (`lpp_live_...`).
    pub fn new(key: impl Into<String>) -> Pro {
        Pro {
            key: key.into(),
            base: DEFAULT_BASE_URL.to_string(),
            agent: ureq::AgentBuilder::new()
                .timeout(Duration::from_secs(60))
                .user_agent(concat!("llm-prices-rs/", env!("CARGO_PKG_VERSION")))
                .build(),
        }
    }

    /// A client with the key in the `LLM_PRICES_KEY` environment variable.
    pub fn from_env() -> Result<Pro, ProError> {
        match std::env::var("LLM_PRICES_KEY") {
            Ok(k) if !k.trim().is_empty() => Ok(Pro::new(k.trim())),
            _ => Err(ProError::MissingKey),
        }
    }

    /// Use another base URL (tests, proxies).
    pub fn with_base_url(mut self, url: impl Into<String>) -> Pro {
        self.base = url.into().trim_end_matches('/').to_string();
        self
    }

    fn send(&self, req: ureq::Request, body: Option<(&str, &str)>) -> Result<Value, ProError> {
        let req = req.set("Authorization", &format!("Bearer {}", self.key));
        let res = match body {
            Some((ct, b)) => req.set("Content-Type", ct).send_string(b),
            None => req.call(),
        };
        let res = match res {
            Ok(r) => r,
            Err(ureq::Error::Status(code, r)) => {
                let msg = r
                    .into_string()
                    .ok()
                    .and_then(|t| serde_json::from_str::<Value>(&t).ok())
                    .and_then(|v| v.get("error").and_then(|e| e.as_str()).map(String::from))
                    .unwrap_or_default();
                return Err(match code {
                    401 => ProError::Unauthorized(msg),
                    402 => ProError::PaymentRequired(msg),
                    _ => ProError::Http(code, msg),
                });
            }
            Err(e) => return Err(ProError::Transport(e.to_string())),
        };
        let text = res
            .into_string()
            .map_err(|e| ProError::Transport(e.to_string()))?;
        serde_json::from_str(&text).map_err(|e| ProError::Decode(e.to_string()))
    }

    fn get(&self, path: &str) -> Result<Value, ProError> {
        self.send(self.agent.get(&format!("{}{}", self.base, path)), None)
    }

    fn post(&self, path: &str, ct: &str, body: &str) -> Result<Value, ProError> {
        self.send(
            self.agent.post(&format!("{}{}", self.base, path)),
            Some((ct, body)),
        )
    }

    /// Plan, subscription status and limits for this key.
    pub fn me(&self) -> Result<Value, ProError> {
        self.get("/v1/me")
    }

    /// The live table (`{prices_as_of, count, models: [...]}`); rows have the fields of `prices.json`.
    pub fn prices(&self) -> Result<Value, ProError> {
        self.get("/v1/prices")
    }

    /// Fetch the live catalog once for repeated local cost-routing decisions.
    /// No prompts, token counts or customer identifiers need to leave the app.
    pub fn live_catalog(&self) -> Result<LiveCatalog, ProError> {
        let raw = self.prices()?;
        if raw["unit"] != "USD per 1M tokens" {
            return Err(ProError::Decode("unrecognized live catalog unit".into()));
        }
        let catalog: LiveCatalog =
            serde_json::from_value(raw).map_err(|e| ProError::Decode(e.to_string()))?;
        if catalog.models.is_empty() || catalog.prices_as_of.is_empty() {
            return Err(ProError::Decode("empty live catalog".into()));
        }
        let mut seen = std::collections::HashSet::new();
        if catalog.models.iter().any(|r| {
            r.provider.is_empty() || r.model.is_empty() || !seen.insert((&r.provider, &r.model))
        }) {
            return Err(ProError::Decode(
                "ambiguous live catalog model identity".into(),
            ));
        }
        Ok(catalog)
    }

    /// The live table for one provider.
    pub fn provider_prices(&self, provider: &str) -> Result<Value, ProError> {
        self.get(&format!("/v1/prices?provider={}", enc(provider)))
    }

    /// One model's live row and capability data (context window, tools, vision).
    pub fn price(&self, provider: &str, model: &str) -> Result<Value, ProError> {
        self.get(&format!("/v1/prices/{}/{}", enc(provider), enc_path(model)))
    }

    /// Every price the model has had since tracking began (`{points: [...]}`).
    pub fn history(&self, provider: &str, model: &str) -> Result<Value, ProError> {
        self.get(&format!(
            "/v1/history/{}/{}",
            enc(provider),
            enc_path(model)
        ))
    }

    /// Up to 200 changes after `cursor`. Store `next_cursor` and pass it next time.
    pub fn changes(&self, cursor: u64) -> Result<ChangesPage, ProError> {
        let v = self.get(&format!("/v1/changes?cursor={cursor}&limit=200"))?;
        serde_json::from_value(v).map_err(|e| ProError::Decode(e.to_string()))
    }

    /// Every change after `cursor`, following pages to the head of the log.
    pub fn all_changes(&self, mut cursor: u64) -> Result<Vec<Change>, ProError> {
        let mut out = Vec::new();
        loop {
            let page = self.changes(cursor)?;
            let more = page.has_more && page.next_cursor > cursor;
            cursor = page.next_cursor;
            out.extend(page.events);
            if !more {
                return Ok(out);
            }
        }
    }

    /// Reprice the same usage at midnight UTC on the given date (YYYY-MM-DD) and today.
    pub fn price_impact(&self, usage: &Value, since: &str) -> Result<Value, ProError> {
        let path = format!("/v1/impact?since={}", enc(since));
        self.post(&path, "application/json", &usage.to_string())
    }

    /// Compare a usage CSV against the same two rate cards.
    pub fn price_impact_csv(&self, csv: &str, since: &str) -> Result<Value, ProError> {
        let path = format!("/v1/impact?since={}", enc(since));
        self.post(&path, "text/csv", csv)
    }

    /// Exact bill for usage given as JSON: rows, an OpenAI organization usage export or an
    /// Anthropic usage report.
    pub fn bill(&self, usage: &Value) -> Result<Value, ProError> {
        self.post("/v1/bill", "application/json", &usage.to_string())
    }

    /// Exact bill for a usage CSV (`date, model, input_tokens, output_tokens, cached_input_tokens, ...`).
    pub fn bill_csv(&self, csv: &str) -> Result<Value, ProError> {
        self.post("/v1/bill", "text/csv", csv)
    }

    /// Cheapest mix for usage and constraints, with monthly and yearly savings. `body` is
    /// `{"usage": ..., "constraints": {...}}` or an export with a `constraints` field.
    pub fn optimize(&self, body: &Value) -> Result<Value, ProError> {
        self.post("/v1/optimize", "application/json", &body.to_string())
    }

    /// [`Pro::optimize`] for a usage CSV with default constraints (same model at other
    /// providers only, so quality is unchanged).
    pub fn optimize_csv(&self, csv: &str) -> Result<Value, ProError> {
        self.post("/v1/optimize", "text/csv", csv)
    }

    /// Alert rules on this key.
    pub fn alerts(&self) -> Result<Value, ProError> {
        self.get("/v1/alerts")
    }

    /// Create an alert rule, e.g. `{"providers":["openai"],"min_abs_pct":5,"url":"https://..."}`.
    /// A webhook rule's signing secret is returned once.
    pub fn create_alert(&self, rule: &Value) -> Result<Value, ProError> {
        self.post("/v1/alerts", "application/json", &rule.to_string())
    }

    /// Delete an alert rule.
    pub fn delete_alert(&self, id: &str) -> Result<Value, ProError> {
        self.send(
            self.agent
                .delete(&format!("{}/v1/alerts/{}", self.base, enc(id))),
            None,
        )
    }

    /// Changes after `cursor` that match this key's alert rules (pull delivery).
    pub fn alert_events(&self, cursor: u64) -> Result<ChangesPage, ProError> {
        let v = self.get(&format!("/v1/alerts/events?cursor={cursor}"))?;
        serde_json::from_value(v).map_err(|e| ProError::Decode(e.to_string()))
    }

    /// A Stripe billing portal link for this key's subscription.
    pub fn billing_portal(&self) -> Result<String, ProError> {
        let v = self.post("/v1/billing", "application/json", "{}")?;
        v.get("url")
            .and_then(|u| u.as_str())
            .map(String::from)
            .ok_or_else(|| ProError::Decode("no url".into()))
    }
}

fn enc(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    for b in s.bytes() {
        if b.is_ascii_alphanumeric() || b"-._~".contains(&b) {
            out.push(b as char);
        } else {
            out.push_str(&format!("%{b:02X}"));
        }
    }
    out
}

fn enc_path(s: &str) -> String {
    s.split('/').map(enc).collect::<Vec<_>>().join("/")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn encodes_model_ids() {
        assert_eq!(
            enc_path("anthropic/claude-opus-4.1"),
            "anthropic/claude-opus-4.1"
        );
        assert_eq!(enc("us.anthropic.claude:0"), "us.anthropic.claude%3A0");
    }

    #[test]
    fn decodes_a_changes_page() {
        let v = serde_json::json!({"cursor":0,"next_cursor":2,"head":2,"has_more":false,"events":[
            {"seq":1,"at":"2026-12-14T11:47:50Z","provider":"openai","model":"gpt-6-sol","kind":"changed","field":"input","old":2.0,"new":1.5,"change_pct":-25.0},
            {"seq":2,"at":"2026-12-14T11:47:50Z","provider":"openai","model":"gpt-6.3-astra","kind":"added","new":{"input":8,"output":40}}]});
        let p: ChangesPage = serde_json::from_value(v).unwrap();
        assert_eq!(p.events[0].change_pct, Some(-25.0));
        assert_eq!(p.events[1].field, None);
    }

    #[test]
    fn missing_key_points_to_pricing() {
        assert!(ProError::MissingKey
            .to_string()
            .contains("prices.tensorust.com"));
    }

    #[test]
    fn live_catalog_prices_new_models_without_a_rebuild() {
        let catalog: LiveCatalog = serde_json::from_value(serde_json::json!({
            "prices_as_of":"2026-12-19T12:00:00Z",
            "models":[{"provider":"openai","model":"new-model","input":2.0,"output":8.0},
                      {"provider":"other","model":"new-model","input":null,"output":1.0},
                      {"provider":"openai","model":"retired","input":1.0,"output":1.0,"status":"retired"}]
        })).unwrap();
        assert_eq!(
            catalog
                .lookup("openai", "new-model")
                .unwrap()
                .cost(500_000, 125_000),
            Some(2.0)
        );
        assert_eq!(
            catalog.lookup("other", "new-model").unwrap().cost(100, 100),
            None
        );
        assert!(catalog.lookup("openai", "retired").is_none());
    }
}
