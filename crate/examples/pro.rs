//! llm-prices Pro: follow every price change and price your real usage.
//!
//! ```sh
//! LLM_PRICES_KEY=lpp_live_... cargo run --example pro --features pro -- usage.csv
//! ```
//!
//! Keys: https://prices.tensorust.com/?channel=crate#pricing

use llm_prices::pro::{Pro, ProError};

fn main() -> Result<(), ProError> {
    if let Some(note) = llm_prices::staleness_note(14) {
        eprintln!("{note}");
    }
    let pro = Pro::from_env()?;

    // The last 200 price changes up to the head of the log.
    let head = pro.changes(0)?.head;
    let page = pro.changes(head.saturating_sub(200))?;
    for c in &page.events {
        match c.kind.as_str() {
            "changed" => println!(
                "{} {}/{} {}: {} -> {}",
                &c.at[..10],
                c.provider,
                c.model,
                c.field.as_deref().unwrap_or(""),
                c.old,
                c.new
            ),
            kind => println!("{} {}/{} {kind}", &c.at[..10], c.provider, c.model),
        }
    }

    // Price a usage CSV (date, model, input_tokens, output_tokens, cached_input_tokens) and
    // find the cheapest routes for the same models.
    if let Some(path) = std::env::args().nth(1) {
        let csv = std::fs::read_to_string(&path).map_err(|e| ProError::Transport(e.to_string()))?;
        let plan = pro.optimize_csv(&csv)?;
        println!(
            "monthly: ${} now, ${} optimized, ${} saved ({}%)",
            plan["current_monthly_usd"],
            plan["optimized_monthly_usd"],
            plan["saved_monthly_usd"],
            plan["saved_pct"]
        );
        for w in plan["workloads"].as_array().into_iter().flatten() {
            println!(
                "  {} -> {} ({}): save ${}/month",
                w["route"],
                w["recommended"]["route"],
                w["recommended"]["kind"],
                w["recommended"]["saved_monthly_usd"]
            );
        }
    }
    Ok(())
}
